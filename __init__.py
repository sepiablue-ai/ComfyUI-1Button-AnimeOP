import gc
import os
import random
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np
import torch
import comfy.model_management as mm
import folder_paths


# =============================================================================
# 2層構造「掛け算ガチャ」データ定義（v4：完全汎用・大規模掛け算ガチャ版）
# - 層1: 全体テーマ（8種）
# - 層2: 5軸独立掛け算ガチャ
#   ① キャラの動き（強度別プール：静14種 / 中14種 / 強14種 = 計42種、重複なし抽選）
#   ② 舞台・背景（20種の開放的屋外ロケーション、重複なし抽選）
#   ③ 構図・ショットサイズ（12種の独立ガチャ軸、重複なし抽選で顔アップ偏りを防止）
#   ④ 自然な光・雰囲気演出（10種）
#   ⑤ カメラワーク（強度別 静6 / 中6 / 強6 = 計18種）
# - 性別・衣装・髪型バイアス 0件（完全中立）
# =============================================================================

GLOBAL_THEMES = {
    "summer_blue_sky": {
        "label": "夏の青空と入道雲 (Summer Blue Sky)",
        "prompt": (
            "bright summer blue sky, towering white cumulonimbus clouds, "
            "natural crisp daytime sunlight, vivid clean 2D anime cel shading, refreshing azure palette"
        ),
    },
    "golden_hour_sunset": {
        "label": "夕暮れの逆光 (Golden Hour Sunset)",
        "prompt": (
            "golden hour sunset sky, warm amber and orange sunlight, long natural shadows, "
            "emotional nostalgic 2D anime cel shading, soft warm rim light"
        ),
    },
    "rainy_night_neon": {
        "label": "雨上がりの夜の街 (After-Rain Neon Night)",
        "prompt": (
            "after the rain at night, clear reflections on wet asphalt, warm city streetlights, "
            "cool indigo and magenta 2D anime night cel shading, crisp night air"
        ),
    },
    "spring_cherry_blossom": {
        "label": "春の桜吹雪 (Spring Cherry Blossom)",
        "prompt": (
            "gentle spring afternoon sky, a few soft pink cherry blossom petals drifting slowly in the air, "
            "natural soft sunlight, warm pastel 2D anime cel shading"
        ),
    },
    "crisp_early_morning": {
        "label": "澄んだ早朝 (Crisp Early Morning)",
        "prompt": (
            "crisp early morning pale blue sky, light distant morning haze, fresh soft morning sunlight, "
            "clean transparent 2D anime cel shading"
        ),
    },
    "starry_twilight": {
        "label": "星降る黄昏 (Starry Magic Hour)",
        "prompt": (
            "magic hour twilight sky transitioning from soft violet to deep blue, subtle first evening stars, "
            "calm clear evening atmosphere, rich 2D anime cel shading"
        ),
    },
    "autumn_crimson_leaves": {
        "label": "秋の紅葉と茜空 (Autumn Crimson Sky)",
        "prompt": (
            "clear autumn afternoon sky, warm crimson and amber maple foliage, crisp autumn sunlight, "
            "rich nostalgic 2D anime cel shading, warm seasonal contrast"
        ),
    },
    "winter_soft_snow": {
        "label": "淡雪舞う冬の晴天 (Crisp Winter Snow)",
        "prompt": (
            "clear pale winter sky, sparse delicate snowflakes drifting gently in crisp cold air, "
            "bright winter sunlight, clean transparent cool-toned 2D anime cel shading"
        ),
    },
}

# 20種の開放的単一屋外ロケーション（12シーン重複なしシャッフル抽選）
STAGE_BACKGROUNDS = [
    "an open-air rooftop with chain-link fencing overlooking a sprawling modern city",
    "an open-air outdoor train station platform with distant tracks and overhead power lines",
    "a straight coastal hillside road overlooking the sparkling ocean below",
    "a wide grassy riverbank promenade beside a calm river and a distant steel truss bridge",
    "an open outdoor pedestrian overpass bridge above a sunlit city avenue",
    "a breezy green hilltop meadow overlooking a distant town skyline",
    "a wide tree-lined suburban street with utility poles and sunlit storefronts",
    "a quiet outdoor lakeside wooden pier overlooking open water and distant hills",
    "a sunlit open-air park plaza with paved walkways and green trees",
    "a wide outdoor stone shrine stairway framed by green foliage and red torii gates",
    "an expansive seaside concrete promenade beside gentle ocean waves",
    "an open scenic hillside observation terrace overlooking the wide town below",
    "a sunlit outdoor railway crossing road with distant hills and clear sky",
    "a wide stone-paved harbor walkway lined with mooring bollards and open sea",
    "a long open-air outdoor stone staircase descending toward a coastal town",
    "a broad sunlit flower-field hillside overlooking a peaceful valley",
    "a wide arched bridge walkway spanning across a shimmering urban river",
    "a quiet riverside park path with wooden benches and lush trees",
    "an elevated hilltop overlook with a wooden bench facing the distant skyline",
    "a wide sunlit promenade alongside a canal with reflections on the water",
]

# 12種の独立した構図・ショットサイズ軸（重複なしシャッフル抽選で顔アップ偏りを根絶）
SHOT_COMPOSITIONS = [
    {
        "tag": "extreme_wide",
        "allow_dynamic": True,
        "text": "extreme wide establishing shot showing the character's full body small within the vast expansive scenery",
    },
    {
        "tag": "rule_of_thirds_full",
        "allow_dynamic": True,
        "text": "wide full-body shot framed with the rule of thirds, showing the character from head to toe with generous scenic sky and landscape",
    },
    {
        "tag": "low_angle_full",
        "allow_dynamic": True,
        "text": "dramatic low-angle full-body shot looking upward so the expansive sky fills two-thirds of the frame behind the character",
    },
    {
        "tag": "high_angle_wide",
        "allow_dynamic": True,
        "text": "elevated high-angle wide shot looking down diagonally over the character's full body and the scenic pathway below",
    },
    {
        "tag": "over_shoulder_wide",
        "allow_dynamic": False,
        "text": "over-the-shoulder wide shot from behind and slightly to the side, revealing the sweeping landscape ahead",
    },
    {
        "tag": "side_profile_wide",
        "allow_dynamic": True,
        "text": "clean side-profile medium-wide shot showing the character from the side moving or gazing horizontally across the wide frame",
    },
    {
        "tag": "foreground_parallax",
        "allow_dynamic": True,
        "text": "foreground-parallax medium-wide shot framed past softly blurred roadside trees or railings passing in the near foreground",
    },
    {
        "tag": "diagonal_full_body",
        "allow_dynamic": True,
        "text": "three-quarter full-body shot from a diagonal angle emphasizing spatial depth along the open pathway",
    },
    {
        "tag": "off_center_right_wide",
        "allow_dynamic": True,
        "text": "cinematic off-center wide shot placing the character's full figure on the right third against a sweeping open horizon",
    },
    {
        "tag": "off_center_left_wide",
        "allow_dynamic": True,
        "text": "cinematic off-center wide shot placing the character's full figure on the left third against the expansive vista",
    },
    {
        "tag": "waist_up_medium",
        "allow_dynamic": False,
        "text": "waist-up medium shot with balanced background depth and clear relaxed posture",
    },
    {
        "tag": "emotional_closeup",
        "allow_dynamic": False,
        "text": "intimate chest-up close-up focusing on the character's expressive eyes and calm silent expression",
    },
]

# 10種の自然なアニメ背景光（過剰発光・魔法粒子・効果線なし）
LIGHT_EFFECTS = [
    "natural crisp sunlight with clean anime cel-shaded shadows and subtle rim light along the character's shoulders",
    "soft natural daylight with gentle atmospheric depth and clean specular highlights",
    "warm natural side-lighting casting long crisp shadows across the ground",
    "gentle natural backlight from the sky with clean balanced exposure and soft silhouette edge",
    "clear outdoor illumination with rich vibrant anime background colors and natural contrast",
    "soft natural reflections from sky and water illuminating the scenery evenly",
    "dappled natural tree-leaf shadows gently patterned across the pavement and clothing",
    "clear bright open-sky lighting with crisp horizon depth and vivid architectural detail",
    "soft directional sunlight glancing across railings and foliage with clean cel-shaded contrast",
    "calm atmospheric daylight with distant hills softly layered in natural aerial perspective",
]

# 強度別カメラワーク（各6種）
CAMERA_QUIET = [
    "slow steady push-in camera movement with clean stable framing",
    "gentle slow vertical tilt up from the scenery and ground to the character",
    "steady calm tripod-like framing with very subtle breathing drift",
    "slow smooth lateral pan revealing the expansive outdoor scenery",
    "gradual slow pullback widening the view of the sky and landscape",
    "gentle slow arc glide shifting the background perspective smoothly",
]

CAMERA_MEDIUM = [
    "smooth side-tracking camera moving steadily in parallel with the character",
    "gentle smooth arc camera glide moving around the character's front-side angle",
    "steady slightly low-angle tracking shot framing the character against the open sky",
    "smooth gradual pullback shot opening up the wide anime landscape",
    "smooth forward-gliding dolly shot advancing steadily along the pathway",
    "gentle diagonal crane-like glide following the character's movement smoothly",
]

CAMERA_DYNAMIC = [
    "smooth steady side-tracking shot keeping pace beside the character from left to right",
    "energetic smooth dolly-in accelerating cleanly toward the character",
    "smooth wide sweeping arc camera gliding steadily across the front in the open outdoor space",
    "dynamic low-angle tracking shot moving smoothly ahead of the character's forward motion",
    "sweeping elevated tracking shot gliding swiftly along the open pathway",
    "fluid wide-angle pullback capturing full-body motion and sweeping sky parallax",
]

# 静止・その場系アクション専用カメラ（前進トラッキングによる浮遊・スケート移動を構造的に防止）
CAMERA_STATIONARY = [
    "slow steady push-in camera movement while the character remains firmly grounded in place",
    "smooth wide sweeping arc camera gliding steadily across the front while the character stands firmly in place",
    "gradual smooth pullback widening the view of the sky and landscape around the grounded character",
    "gentle slow vertical tilt up from the ground to the character standing steadily in place",
    "slow smooth lateral pan revealing the expansive outdoor scenery around the stationary character",
    "steady calm tripod-like framing with subtle breathing drift while the character stays firmly planted",
]

# 強度別キャラの動きプール（静14種 / 中14種 / 強14種 = 計42種、すべて完全中立）
# 各タプル: (action_text, is_moving) — is_moving=False には追従トラッキングカメラを当てない
ACTIONS_QUIET = [
    ("sits peacefully on an outdoor wooden park bench gazing up at the wide open sky with a calm closed-lip smile", False),
    ("stands comfortably in the middle of the wide open paved walkway, looking out quietly over the expansive scenery", False),
    ("stands firmly in place and raises one open hand toward the bright sky, admiring the natural light through their fingers in silence", False),
    ("stands calmly firmly grounded on the open walkway overlooking the distant cityscape with relaxed posture and a serene silent expression", False),
    ("stands steadily in place and slowly opens their eyes, gazing toward the distant horizon with quiet anticipation", False),
    ("stands calmly on the broad open plaza with both hands relaxed at their sides while taking in the open vista", False),
    ("pauses calmly on a wide stone landing with both feet planted, catching their breath with a peaceful closed-mouth smile", False),
    ("stands steadily in the warm natural sunlight, gently squinting while looking out across the wide landscape", False),
    ("stands firmly in place and turns their head slowly over one shoulder to glance back with a soft gentle closed-lip smile", False),
    ("stands comfortably in the center of the flat scenic plaza as the open sky stretches wide behind them", False),
    ("stands calmly watching drifting clouds slowly cross the vast sky in a quiet contemplative moment", False),
    ("stands steadily and places one hand gently over their chest in quiet resolve while gazing forward", False),
    ("stands tall with both feet firmly planted in an iconic calm key-visual stance looking warmly toward the viewer", False),
    ("comes to a gentle peaceful halt on the flat walkway and gazes serenely across the sunlit horizon", False),
]

ACTIONS_MEDIUM = [
    ("walks lightly from left to right along the scenic pathway with natural footsteps and relaxed everyday rhythm", True),
    ("descends a wide outdoor stone staircase at a lively easygoing pace with clear steady footsteps", True),
    ("strolls forward along the broad sunlit walkway with a relaxed stride and a calm gentle smile", True),
    ("walks steadily forward with natural steps and gives a cheerful small wave while keeping their mouth gently closed", True),
    ("rises purposefully from a seated pause on a bench and takes a confident first step forward", True),
    ("strolls across the wide center of the open walkway while glancing happily out over the town below", True),
    ("steps along the sunlit walkway with a light buoyant almost-skipping stride", True),
    ("stands firmly in place and pivots smoothly to face the sunlit horizon, eyes brightening with quiet determination", False),
    ("lightly clenches one fist at their side and takes a decisive walking step forward onto the open path", True),
    ("climbs up a broad outdoor stairway step by step while looking steadily toward the sky at the top", True),
    ("walks briskly along the waterside promenade with natural relaxed arm swing and clear footsteps", True),
    ("pauses briefly on the wide sunlit sidewalk, then steps forward brightly along the open path", True),
    ("walks energetically up a gentle hillside road overlooking the expansive town", True),
    ("gestures lightly toward the distant horizon while strolling steadily across the wide open space", True),
]

ACTIONS_DYNAMIC = [
    ("pushes off cleanly and breaks into a smooth steady jog from left to right along the open path with natural running strides", True),
    ("climbs briskly up a wide outdoor staircase with lively athletic balance", True),
    ("hops lightly off a low stone step and lands smoothly in stride with joyful energy", True),
    ("leaps gracefully into the air in a joyful full-body jump against the vast open sky and lands cleanly", True),
    ("turns mid-stride while jogging forward and reaches one hand warmly toward the camera with a bright smile", True),
    ("stands firmly planted on the flat ground and spreads both arms wide open against the expansive sky in an exhilarating triumphant pose", False),
    ("executes a fluid cheerful spin in place on the wide open plaza and faces forward confidently", False),
    ("jogs smoothly downhill along a straight coastal road with natural balanced running form and clear background scenery", True),
    ("jogs smoothly from left to right along the straight tree-lined path with natural relaxed running strides", True),
    ("jogs up to the flat scenic plaza and plants both feet firmly in a bold heroic stance", True),
    ("stands firmly planted in place on the flat walkway and raises one arm high toward the open sky in a dynamic inspiring anime opening gesture", False),
    ("takes a bold energetic stride forward with bright determined eyes and strong posture", True),
    ("jogs steadily forward along the straight scenic pathway toward the front-left of the frame with natural motion", True),
    ("skips and bounds playfully forward along the wide sunlit promenade with lively anime motion", True),
]

# 60秒アニメOPの音楽展開に応じた12シーンの強度設計（具体的な中身はすべて5軸掛け算ガチャで抽選）
SCENE_INTENSITIES = [
    ("Intro 1 (00-05s)", "quiet"),
    ("Intro 2 (05-10s)", "quiet"),
    ("Verse A1 (10-15s)", "medium"),
    ("Verse A2 (15-20s)", "quiet"),
    ("Pre-Chorus B1 (20-25s)", "medium"),
    ("Pre-Chorus B2 (25-30s)", "medium"),
    ("Chorus 1 (30-35s)", "dynamic"),
    ("Chorus 2 (35-40s)", "dynamic"),
    ("Chorus 3 (40-45s)", "dynamic"),
    ("Chorus 4 (45-50s)", "dynamic"),
    ("Outro 1 (50-55s)", "quiet"),
    ("Outro 2 (55-60s)", "quiet"),
]


def _pick_camera(rng: random.Random, intensity: str, is_moving: bool) -> str:
    if not is_moving:
        return rng.choice(CAMERA_STATIONARY)
    if intensity == "quiet":
        return rng.choice(CAMERA_QUIET)
    if intensity == "medium":
        return rng.choice(CAMERA_MEDIUM)
    return rng.choice(CAMERA_DYNAMIC)


def _format_ref2va_prompt(
    character_desc: str,
    theme_prompt: str,
    shot_text: str,
    action: str,
    background: str,
    light_fx: str,
    camera: str,
    prompt_format: str,
) -> str:
    char_line = character_desc.strip() or (
        "the exact same 2D anime character shown in <Picture 1>, "
        "strictly preserving their exact face, eyes, hairstyle, hair length, hair silhouette, body proportions, and complete outfit consistently"
    )
    strict_rules = (
        "Strictly keep <Subject 1>'s exact hairstyle, hair length, hair silhouette, and complete outfit from <Picture 1> consistent in every frame. "
        "Single cohesive continuous outdoor environment with clean painted anime scenery, crisp realistic spatial perspective, and natural daylight. "
        "The character's mouth stays gently closed in a calm serene expression with completely still lips. "
        "Clean cinema-grade 2D animation frame with pure environmental backgrounds and clear open scenery."
    )
    if prompt_format == "compact_en":
        return (
            f"2D anime opening animation, high-budget cel-shaded anime art style. "
            f"Framing: {shot_text}. "
            f"<Subject 1> ({char_line}) {action} in {background}. "
            f"{light_fx}. Camera: {camera}. Global atmosphere: {theme_prompt}. "
            f"Smooth 24fps anime motion, clean lineart, vibrant natural colors. {strict_rules}"
        )

    return (
        "subject_definitions:\n"
        f"<Subject 1> is {char_line}.\n"
        f"<Subject 2> is {background}, rendered as a single continuous open outdoor location in vibrant high-budget 2D anime art style.\n\n"
        "summary:\n"
        f"A 5-second 2D anime opening sequence clip ({shot_text}) featuring <Subject 1> from <Picture 1> in <Subject 2>, "
        "strictly maintaining the character's exact hairstyle, hair length, facial features, and outfit with natural anime lighting and calm closed-lip visual performance.\n\n"
        "retention_analysis:\n"
        "<Subject 1> fully preserves the exact facial features, eye color, hairstyle, hair length, hair silhouette, body proportions, and complete outfit from <Picture 1> consistently across the entire 5-second shot.\n\n"
        "detailed_description:\n"
        f"[Shot 1] (0.0s-5.0s) High-budget 2D anime opening animation, clean cel-shaded anime art style, crisp lineart, vibrant natural colors. "
        f"Shot composition: {shot_text}. "
        f"In <Subject 2>, <Subject 1> {action}. "
        f"Lighting and atmosphere: {theme_prompt}; {light_fx}. "
        f"Camera movement: {camera}. "
        f"Fluid natural 24fps anime motion, consistent anatomy. {strict_rules}\n\n"
        "overall_soundscape:\n"
        "Soft quiet natural outdoor breeze and subtle distant environmental ambience only.\n\n"
        "non_diegetic_music:\n"
        "Quiet ambient hush."
    )


class AnimeOP_PromptGacha:
    CATEGORY = "AnimeOP"
    FUNCTION = "generate"
    RETURN_TYPES = ("STRING",) * 14
    RETURN_NAMES = (
        "theme_label",
        "scene_01",
        "scene_02",
        "scene_03",
        "scene_04",
        "scene_05",
        "scene_06",
        "scene_07",
        "scene_08",
        "scene_09",
        "scene_10",
        "scene_11",
        "scene_12",
        "summary",
    )

    @classmethod
    def INPUT_TYPES(cls):
        theme_choices = ["random"] + list(GLOBAL_THEMES.keys())
        return {
            "required": {
                "seed": ("INT", {"default": 831001, "min": 0, "max": 0xFFFFFFFFFFFFFFFF}),
                "theme_mode": (theme_choices, {"default": "random"}),
                "prompt_format": (["ref2va_structured", "compact_en"], {"default": "ref2va_structured"}),
                "character_desc": (
                    "STRING",
                    {
                        "multiline": True,
                        "default": (
                            "the exact same 2D anime character shown in <Picture 1>, "
                            "strictly preserving their exact face, eyes, hairstyle, hair length, hair silhouette, body proportions, and complete outfit consistently"
                        ),
                    },
                ),
            }
        }

    def generate(self, seed, theme_mode, prompt_format, character_desc):
        rng = random.Random(int(seed))
        if theme_mode == "random" or theme_mode not in GLOBAL_THEMES:
            theme_key = rng.choice(list(GLOBAL_THEMES.keys()))
        else:
            theme_key = theme_mode
        theme = GLOBAL_THEMES[theme_key]

        # 各プールをシャッフルして12シーン重複なし抽選（掛け算ガチャ）
        backgrounds = list(STAGE_BACKGROUNDS)
        rng.shuffle(backgrounds)

        quiet_pool = list(ACTIONS_QUIET)
        medium_pool = list(ACTIONS_MEDIUM)
        dynamic_pool = list(ACTIONS_DYNAMIC)
        rng.shuffle(quiet_pool)
        rng.shuffle(medium_pool)
        rng.shuffle(dynamic_pool)
        pool_map = {"quiet": quiet_pool, "medium": medium_pool, "dynamic": dynamic_pool}

        # 構図・ショットサイズ12種をランダムシャッフル（動的シーンには全身/ワイド系が当たるよう整合）
        shots = list(SHOT_COMPOSITIONS)
        rng.shuffle(shots)
        # もし dynamic シーンに allow_dynamic=False の構図が当たった場合、非dynamicシーンとスワップ
        for idx, (_, intensity) in enumerate(SCENE_INTENSITIES):
            if intensity == "dynamic" and not shots[idx]["allow_dynamic"]:
                for j, (_, other_int) in enumerate(SCENE_INTENSITIES):
                    if other_int != "dynamic" and shots[j]["allow_dynamic"]:
                        shots[idx], shots[j] = shots[j], shots[idx]
                        break

        scenes = []
        summary_lines = [f"Seed: {seed}", f"Global Theme: {theme['label']}", ""]
        for idx, (part_name, intensity) in enumerate(SCENE_INTENSITIES):
            action, is_moving = pool_map[intensity].pop()
            bg = backgrounds[idx]
            shot = shots[idx]
            fx = rng.choice(LIGHT_EFFECTS)
            cam = _pick_camera(rng, intensity, is_moving)
            prompt = _format_ref2va_prompt(
                character_desc=character_desc,
                theme_prompt=theme["prompt"],
                shot_text=shot["text"],
                action=action,
                background=bg,
                light_fx=fx,
                camera=cam,
                prompt_format=prompt_format,
            )
            scenes.append(prompt)
            move_tag = "move" if is_moving else "stay"
            summary_lines.append(
                f"Scene {idx + 1:02d} [{part_name} | {shot['tag']} | {move_tag}]: {action} | BG: {bg}"
            )

        summary = "\n".join(summary_lines)
        return (theme["label"], *scenes, summary)


def _get_memory_stats_str():
    vram_alloc = 0.0
    vram_reserved = 0.0
    if torch.cuda.is_available():
        vram_alloc = torch.cuda.memory_allocated() / (1024 ** 2)
        vram_reserved = torch.cuda.memory_reserved() / (1024 ** 2)
    rss_mb = -1.0
    try:
        import psutil
        rss_mb = psutil.Process(os.getpid()).memory_info().rss / (1024 ** 2)
    except Exception:
        pass
    return f"VRAM alloc={vram_alloc:.1f}MB reserved={vram_reserved:.1f}MB | RAM RSS={rss_mb:.1f}MB"


class AnimeOP_PurgeMemory:
    """
    Step 2: 強制メモリ解放＆実行順制御ノード。
    YuE2のAUDIO出力を受け取った後でのみモデルアンロード＆GCを実行し、
    AUDIOとキャラクター参照IMAGEを動画生成側へパススルーすることで
    「YuE2完了 → メモリ解放 → MiniMax H3読み込み」の実行順序を保証する。
    """

    CATEGORY = "AnimeOP"
    FUNCTION = "purge"
    RETURN_TYPES = ("AUDIO", "IMAGE", "STRING")
    RETURN_NAMES = ("audio", "gate_image", "memory_log")

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "audio": ("AUDIO",),
                "image": ("IMAGE",),
                "unload_models": ("BOOLEAN", {"default": True}),
                "free_cache": ("BOOLEAN", {"default": True}),
            },
            "optional": {
                "label": ("STRING", {"default": "After YuE2 -> Before H3"}),
            },
        }

    def purge(self, audio, image, unload_models=True, free_cache=True, label="Purge"):
        before = _get_memory_stats_str()
        if unload_models:
            mm.unload_all_models()
        if free_cache:
            mm.soft_empty_cache(force=True)
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            try:
                torch.cuda.ipc_collect()
            except Exception:
                pass
        after = _get_memory_stats_str()
        log_msg = f"[AnimeOP_PurgeMemory:{label}] BEFORE: {before} -> AFTER: {after}"
        print(log_msg, flush=True)
        return (audio, image, log_msg)


def _find_ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    raise RuntimeError("ffmpeg executable not found. Please install ffmpeg or imageio-ffmpeg.")


class AnimeOP_SaveSceneClip:
    """
    1シーン分のIMAGEバッチを即座に一時MP4へ書き出してメモリ解放するノード。
    prev_clip_path を接続することで12シーンの厳密な逐次実行を保証する。
    """

    CATEGORY = "AnimeOP"
    FUNCTION = "save_clip"
    RETURN_TYPES = ("STRING", "IMAGE")
    RETURN_NAMES = ("clip_path", "next_gate_image")

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "images": ("IMAGE",),
                "gate_image": ("IMAGE",),
                "scene_index": ("INT", {"default": 1, "min": 1, "max": 99}),
                "fps": ("FLOAT", {"default": 24.0, "min": 1.0, "max": 120.0, "step": 0.1}),
                "target_frames": ("INT", {"default": 120, "min": 1, "max": 2400}),
                "run_tag": ("STRING", {"default": "anime_op"}),
            },
            "optional": {
                "prev_clip_path": ("STRING", {"default": "", "forceInput": True}),
            },
        }

    def save_clip(
        self,
        images,
        gate_image,
        scene_index,
        fps,
        target_frames,
        run_tag,
        prev_clip_path="",
    ):
        ffmpeg = _find_ffmpeg()
        out_dir = Path(folder_paths.get_temp_directory()) / "anime_op_scenes" / run_tag
        out_dir.mkdir(parents=True, exist_ok=True)
        clip_path = out_dir / f"scene_{scene_index:02d}_{int(time.time() * 1000)}.mp4"

        num_frames = int(images.shape[0])
        h = int(images.shape[1])
        w = int(images.shape[2])

        use_frames = min(num_frames, int(target_frames)) if target_frames > 0 else num_frames
        even_w = w - (w % 2)
        even_h = h - (h % 2)

        cmd = [
            ffmpeg,
            "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", f"{even_w}x{even_h}",
            "-r", f"{fps:.6f}",
            "-i", "-",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "16",
            "-pix_fmt", "yuv420p",
            "-an",
            str(clip_path),
        ]

        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            for i in range(use_frames):
                frame = images[i, :even_h, :even_w, :3]
                frame_u8 = (
                    frame.detach().clamp(0.0, 1.0).mul(255.0).round().to(torch.uint8).cpu().numpy()
                )
                proc.stdin.write(frame_u8.tobytes())
            proc.stdin.close()
            stderr_bytes = proc.stderr.read()
            ret = proc.wait()
            if ret != 0:
                raise RuntimeError(
                    f"ffmpeg failed saving scene {scene_index}: {stderr_bytes.decode('utf-8', errors='replace')}"
                )
        finally:
            if proc.stdin and not proc.stdin.closed:
                proc.stdin.close()

        del images
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        print(
            f"[AnimeOP_SaveSceneClip] Scene {scene_index:02d} saved ({use_frames} frames @ {fps}fps) -> {clip_path}",
            flush=True,
        )
        return (str(clip_path), gate_image)


class AnimeOP_JoinSceneClips:
    """
    複数シーンの一時MP4を連結し、AUDIOと合成して最終MP4をComfyUI/outputへ保存するノード。
    """

    CATEGORY = "AnimeOP"
    FUNCTION = "join_and_save"
    OUTPUT_NODE = True
    RETURN_TYPES = ("VIDEO", "STRING")
    RETURN_NAMES = ("video", "output_mp4_path")

    @classmethod
    def INPUT_TYPES(cls):
        opt = {f"clip_{i:02d}": ("STRING", {"forceInput": True}) for i in range(2, 13)}
        return {
            "required": {
                "clip_01": ("STRING", {"forceInput": True}),
                "audio": ("AUDIO",),
                "filename_prefix": ("STRING", {"default": "AnimeOP/anime_op_1min"}),
                "fps": ("FLOAT", {"default": 24.0, "min": 1.0, "max": 120.0, "step": 0.1}),
                "audio_fade_out_sec": ("FLOAT", {"default": 1.5, "min": 0.0, "max": 10.0, "step": 0.1}),
                "sync_to_audio_duration": ("BOOLEAN", {"default": True}),
            },
            "optional": opt,
        }

    def join_and_save(
        self,
        clip_01,
        audio,
        filename_prefix,
        fps,
        audio_fade_out_sec,
        sync_to_audio_duration=True,
        **kwargs,
    ):
        ffmpeg = _find_ffmpeg()
        clips = [clip_01]
        for i in range(2, 13):
            p = kwargs.get(f"clip_{i:02d}", "")
            if p:
                clips.append(p)

        for p in clips:
            if not os.path.isfile(p):
                raise FileNotFoundError(f"Scene clip not found: {p}")

        out_root = Path(folder_paths.get_output_directory())
        prefix_path = out_root / filename_prefix
        prefix_path.parent.mkdir(parents=True, exist_ok=True)
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        out_mp4 = prefix_path.parent / f"{prefix_path.name}_{timestamp}.mp4"

        waveform = audio["waveform"]
        sample_rate = int(audio["sample_rate"])
        if waveform.ndim == 3:
            waveform = waveform[0]
        elif waveform.ndim == 1:
            waveform = waveform.unsqueeze(0)
        wav_np = waveform.detach().cpu().float().clamp(-1.0, 1.0).numpy()
        wav_i16 = (wav_np.T * 32767.0).astype(np.int16)

        import wave
        with tempfile.TemporaryDirectory(prefix="animeop_join_") as tmpdir:
            tmp_dir_p = Path(tmpdir)
            wav_path = tmp_dir_p / "music.wav"
            with wave.open(str(wav_path), "wb") as wf:
                wf.setnchannels(wav_i16.shape[1])
                wf.setsampwidth(2)
                wf.setframerate(sample_rate)
                wf.writeframes(wav_i16.tobytes())

            base_total_sec = 5.0 * len(clips)
            audio_sec = wav_i16.shape[0] / float(sample_rate)

            use_sync = bool(sync_to_audio_duration) and (audio_sec > 2.0) and (audio_sec < base_total_sec)
            if use_sync:
                target_total_sec = audio_sec
                per_clip_sec = audio_sec / float(len(clips))
                cmd = [ffmpeg, "-y"]
                for p in clips:
                    cmd.extend(["-i", str(Path(p).resolve())])
                cmd.extend(["-i", str(wav_path)])

                filter_parts = []
                concat_inputs = []
                for idx in range(len(clips)):
                    filter_parts.append(
                        f"[{idx}:v]trim=duration={per_clip_sec:.6f},setpts=PTS-STARTPTS,fps={fps:.6f},format=yuv420p[v{idx}]"
                    )
                    concat_inputs.append(f"[v{idx}]")
                filter_parts.append(
                    f"{''.join(concat_inputs)}concat=n={len(clips)}:v=1:a=0[vout]"
                )
                audio_idx = len(clips)
                cmd.extend([
                    "-filter_complex", ";".join(filter_parts),
                    "-map", "[vout]",
                    "-map", f"{audio_idx}:a:0",
                    "-c:v", "libx264",
                    "-preset", "medium",
                    "-crf", "17",
                    "-pix_fmt", "yuv420p",
                    "-c:a", "aac",
                    "-b:a", "192k",
                    "-movflags", "+faststart",
                    "-shortest",
                    str(out_mp4),
                ])
            else:
                target_total_sec = base_total_sec
                concat_txt = tmp_dir_p / "concat.txt"
                lines = []
                for p in clips:
                    escaped = str(Path(p).resolve()).replace("\\", "/").replace("'", "'\\''")
                    lines.append(f"file '{escaped}'")
                concat_txt.write_text("\n".join(lines), encoding="utf-8")

                fade_dur = min(float(audio_fade_out_sec), max(0.0, target_total_sec * 0.2))
                af_filters = []
                if audio_sec < target_total_sec:
                    af_filters.append(f"apad=whole_dur={target_total_sec:.3f}")
                elif fade_dur > 0.0 and target_total_sec > fade_dur:
                    st = max(0.0, target_total_sec - fade_dur)
                    af_filters.append(f"afade=t=out:st={st:.3f}:d={fade_dur:.3f}")

                cmd = [
                    ffmpeg,
                    "-y",
                    "-f", "concat",
                    "-safe", "0",
                    "-i", str(concat_txt),
                    "-i", str(wav_path),
                    "-map", "0:v:0",
                    "-map", "1:a:0",
                    "-c:v", "libx264",
                    "-preset", "medium",
                    "-crf", "17",
                    "-r", f"{fps:.6f}",
                    "-pix_fmt", "yuv420p",
                    "-c:a", "aac",
                    "-b:a", "192k",
                    "-movflags", "+faststart",
                    "-t", f"{target_total_sec:.3f}",
                ]
                if af_filters:
                    cmd.extend(["-af", ",".join(af_filters)])
                cmd.append(str(out_mp4))

            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode != 0:
                raise RuntimeError(f"ffmpeg join failed:\n{res.stderr}")

        rel_sub = str(out_mp4.parent.relative_to(out_root)).replace("\\", "/")
        if rel_sub == ".":
            rel_sub = ""
        print(
            f"[AnimeOP_JoinSceneClips] Final MP4 saved ({len(clips)} clips, synced={use_sync}, dur={target_total_sec:.2f}s) -> {out_mp4}",
            flush=True,
        )
        video_obj = None
        try:
            from comfy_api.latest._input_impl import VideoFromFile
            video_obj = VideoFromFile(str(out_mp4))
        except Exception:
            video_obj = str(out_mp4)
        return {
            "ui": {
                "text": [f"Saved {len(clips)} scenes ({target_total_sec:.2f}s, audio-synced={use_sync}) -> {out_mp4}"],
                "gifs": [
                    {
                        "filename": out_mp4.name,
                        "subfolder": rel_sub,
                        "type": "output",
                        "format": "video/mp4",
                    }
                ],
            },
            "result": (video_obj, str(out_mp4)),
        }


class AnimeOP_LoadAudioPath:
    """
    指定パスのWAV/FLAC/MP3ファイルをComfyUI AUDIO型として読み込むノード。
    動画生成のブラッシュアップ時に、生成済み60秒楽曲を再利用するために使用する。
    """

    CATEGORY = "AnimeOP"
    FUNCTION = "load_audio"
    RETURN_TYPES = ("AUDIO",)
    RETURN_NAMES = ("audio",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "file_path": ("STRING", {"default": ""}),
            }
        }

    def load_audio(self, file_path):
        p = Path(file_path)
        if not p.is_file():
            p_in = Path(folder_paths.get_input_directory()) / file_path
            if p_in.is_file():
                p = p_in
            else:
                raise FileNotFoundError(f"Audio file not found: {file_path}")
        import soundfile as sf
        data, sr = sf.read(str(p), dtype="float32", always_2d=True)
        tensor = torch.from_numpy(data.T).unsqueeze(0).contiguous()
        return ({"waveform": tensor, "sample_rate": int(sr)},)


class AnimeOP_SeedSplit:
    """
    1つのベースシード値から12シーン分の独立した決定論的シード値を生成するノード。
    ユーザー入力のシード値を1箇所変更するだけで全12シーンが一括で切り替わる。
    """

    CATEGORY = "AnimeOP"
    FUNCTION = "split"
    RETURN_TYPES = ("INT",) * 12
    RETURN_NAMES = tuple(f"seed_{i:02d}" for i in range(1, 13))

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "seed": ("INT", {"default": 831001, "min": 0, "max": 0xFFFFFFFFFFFFFFFF}),
            }
        }

    def split(self, seed):
        rng = random.Random(int(seed) ^ 0x5A17A91E)
        return tuple(rng.randint(1, 0x7FFFFFFF) for _ in range(12))


NODE_CLASS_MAPPINGS = {
    "AnimeOP_PromptGacha": AnimeOP_PromptGacha,
    "AnimeOP_SeedSplit": AnimeOP_SeedSplit,
    "AnimeOP_PurgeMemory": AnimeOP_PurgeMemory,
    "AnimeOP_SaveSceneClip": AnimeOP_SaveSceneClip,
    "AnimeOP_JoinSceneClips": AnimeOP_JoinSceneClips,
    "AnimeOP_LoadAudioPath": AnimeOP_LoadAudioPath,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "AnimeOP_PromptGacha": "AnimeOP · 2-Layer Prompt Gacha (12 Scenes)",
    "AnimeOP_SeedSplit": "AnimeOP · Seed Splitter (12 Scenes)",
    "AnimeOP_PurgeMemory": "AnimeOP · Purge Memory & Gate (YuE2 -> H3)",
    "AnimeOP_SaveSceneClip": "AnimeOP · Save Scene Clip (Low RAM)",
    "AnimeOP_JoinSceneClips": "AnimeOP · Join Clips + Audio to MP4",
    "AnimeOP_LoadAudioPath": "AnimeOP · Load Audio Path",
}
