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
# 2層構造「掛け算ガチャ」データ定義（v5：超多彩・16世界観 × 32背景 × 48シチュエーション）
# - 層1: 全体テーマ・世界観（16種）
# - 層2: 5軸独立掛け算ガチャ
#   ① 視覚的に別物のアクション（静16 / 中16 / 強16 = 計48種、走り系は12シーン中最大2回制限）
#   ② 多彩な屋外ロケーション（32種、重複なし抽選）
#   ③ 構図・ショットサイズ（12種の独立ガチャ軸、重複なし抽選）
#   ④ 自然な光・雰囲気演出（10種）
#   ⑤ カメラワーク（強度別 静6 / 中6 / 強6 / 静止専用6）
# - 性別・衣装・髪型バイアス 0件 / 否定文章 0件（完全肯定表現）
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
        "label": "夕暮れの茜空と逆光 (Golden Hour Sunset)",
        "prompt": (
            "golden hour sunset sky, warm amber and crimson sunlight, long natural shadows, "
            "emotional nostalgic 2D anime cel shading, soft warm rim light"
        ),
    },
    "rainy_night_neon": {
        "label": "雨上がりのネオン夜景 (After-Rain Neon Night)",
        "prompt": (
            "after the rain at night, vivid reflections on wet pavement, warm glowing city streetlights, "
            "cool indigo and magenta 2D anime night cel shading, crisp night air"
        ),
    },
    "spring_cherry_blossom": {
        "label": "春の桜吹雪 (Spring Cherry Blossom)",
        "prompt": (
            "gentle spring afternoon sky, soft pink cherry blossom petals drifting slowly in the air, "
            "natural soft sunlight, warm pastel 2D anime cel shading"
        ),
    },
    "crisp_early_morning": {
        "label": "澄んだ早朝と朝霧 (Crisp Early Morning)",
        "prompt": (
            "crisp early morning pale blue sky, light distant morning mist, fresh golden-white morning sunlight, "
            "clean transparent 2D anime cel shading"
        ),
    },
    "starry_twilight": {
        "label": "星降るマジックアワー (Starry Magic Hour)",
        "prompt": (
            "magic hour twilight sky transitioning from soft violet to deep indigo, twinkling evening stars, "
            "calm clear evening atmosphere, rich 2D anime cel shading"
        ),
    },
    "autumn_crimson_leaves": {
        "label": "秋の紅葉と茜空 (Autumn Crimson Maple)",
        "prompt": (
            "clear autumn afternoon sky, warm crimson and amber maple foliage drifting gently, crisp autumn sunlight, "
            "rich nostalgic 2D anime cel shading, warm seasonal contrast"
        ),
    },
    "winter_soft_snow": {
        "label": "淡雪舞う冬の晴天 (Crisp Winter Snow)",
        "prompt": (
            "clear pale winter sky, delicate snowflakes drifting gently in crisp cold air, "
            "bright winter sunlight, clean transparent cool-toned 2D anime cel shading"
        ),
    },
    "summer_fireworks_night": {
        "label": "夏祭りの夜と打ち上げ花火 (Summer Fireworks Night)",
        "prompt": (
            "warm summer festival night sky, colorful blooming fireworks in the distant sky, warm glowing festival lanterns, "
            "vivid celebratory 2D anime night cel shading"
        ),
    },
    "european_old_town": {
        "label": "ヨーロッパ風石畳の旧市街 (European Cobblestone Town)",
        "prompt": (
            "sunny European-inspired old town atmosphere, warm terracotta roofs and stone clocktowers, "
            "crisp Mediterranean blue sky, rich painterly 2D anime cel shading"
        ),
    },
    "sky_citadel_clouds": {
        "label": "雲海の上の天空遺跡 (Sky Citadel above Clouds)",
        "prompt": (
            "vast sunlit sea of fluffy white clouds below a breathtaking azure sky, ancient weathered white stone arches, "
            "grand fantasy 2D anime cel shading, epic bright horizon"
        ),
    },
    "futuristic_neon_city": {
        "label": "近未来サイバー都市 (Futuristic Neon Metropolis)",
        "prompt": (
            "sleek futuristic anime metropolis at dusk, glowing cyan and magenta architectural lights, sleek elevated skyways, "
            "crisp high-contrast sci-fi 2D anime cel shading"
        ),
    },
    "endless_sunflower_field": {
        "label": "満開のひまわり畑と真夏の光 (Endless Sunflower Field)",
        "prompt": (
            "radiant midsummer sky above endless golden blooming sunflowers, bright warm sunshine, "
            "vibrant saturated summer 2D anime cel shading"
        ),
    },
    "aurora_starry_snow": {
        "label": "オーロラ揺らめく星空の雪原 (Aurora Starry Snowfield)",
        "prompt": (
            "deep Arctic night sky illuminated by shimmering emerald and violet aurora curtains and countless stars, "
            "pristine snow reflecting soft starlight, dreamy 2D anime cel shading"
        ),
    },
    "mirror_water_horizon": {
        "label": "鏡面の水面と夕焼け空 (Mirror-Water Horizon)",
        "prompt": (
            "vast shallow crystal mirror-like water perfectly reflecting a dramatic pastel sunset sky and clouds, "
            "ethereal serene 2D anime cel shading, expansive horizon"
        ),
    },
    "firefly_forest_twilight": {
        "label": "ホタル舞う夕暮れの森 (Firefly Forest Twilight)",
        "prompt": (
            "peaceful emerald twilight forest, gentle warm golden fireflies floating softly among lush foliage, "
            "soft atmospheric depth, enchanting 2D anime cel shading"
        ),
    },
}

# 32種の多彩な屋外ロケーション（現代・自然・旅・ファンタジー・遊園地など幅広く収録）
STAGE_BACKGROUNDS = [
    "an open-air rooftop with chain-link fencing overlooking a sprawling modern city",
    "an open-air outdoor train station platform with distant tracks and overhead power lines",
    "a straight coastal hillside road overlooking the sparkling ocean below",
    "a wide grassy riverbank promenade beside a calm river and a distant steel truss bridge",
    "a breezy green hilltop meadow overlooking a distant town skyline",
    "a quiet outdoor lakeside wooden pier overlooking open water and distant hills",
    "a sunlit open-air park plaza with paved walkways, fountains, and green trees",
    "a wide outdoor stone shrine stairway framed by green foliage and red torii gates",
    "a broad sunlit flower-field hillside overlooking a peaceful valley",
    "a sunlit open plaza with a towering Ferris wheel rising in the background",
    "a scenic coastal cape with a tall white lighthouse overlooking the wide ocean",
    "a grand cobblestone European plaza with a historic stone clock tower and fountain",
    "a wide windswept grassy ridge with giant white wind turbines turning slowly in the distance",
    "a hilltop astronomical observatory plaza with a white dome under the open sky",
    "a charming lantern-lined outdoor market street with warm colorful banners",
    "a wide white sandy beach along gentle sparkling ocean waves",
    "a scenic canyon overlook plaza with a majestic waterfall cascading in the distance",
    "a sweeping golden rapeseed flower field stretching toward distant mountains",
    "a grand stone archway plaza surrounded by lush ivy-covered classical columns",
    "a bright courtyard in front of a grand glass botanical conservatory dome",
    "a picturesque brick-paved avenue lined with antique streetlamps and cafe awnings",
    "an enchanting outdoor amusement park promenade with a glowing carousel in the background",
    "a wide sunlit harbor boardwalk with anchored white sailboats swaying gently",
    "a tranquil botanical garden stone path lined with blooming hydrangeas and arches",
    "an expansive lakeside beach with small wooden rowboats resting near the shore",
    "a high mountain summit shrine courtyard overlooking a vast panorama of peaks and clouds",
    "a sunlit university campus courtyard with brick buildings and tall leafy trees",
    "a wide open railway crossing road with distant green hills and clear horizon",
    "a broad sunlit promenade alongside a European-style canal with arched stone bridges",
    "a peaceful hillside orchard path framed by blooming fruit trees and wooden fences",
    "a vast open stone amphitheater terrace facing the expansive sky and horizon",
    "a quiet countryside wooden bus stop beside expansive green rice paddies and mountains",
]

# 12種の独立した構図・ショットサイズ軸（重複なしシャッフル抽選）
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
        "text": "elevated high-angle wide shot looking down diagonally over the character's full body and the scenic ground below",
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
        "text": "foreground-parallax medium-wide shot framed past softly blurred roadside foliage or flowers in the near foreground",
    },
    {
        "tag": "diagonal_full_body",
        "allow_dynamic": True,
        "text": "three-quarter full-body shot from a diagonal angle emphasizing spatial depth along the open ground",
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
        "text": "intimate chest-up close-up focusing on the character's expressive eyes and calm serene expression",
    },
]

# 10種の自然なアニメ背景光
LIGHT_EFFECTS = [
    "natural crisp sunlight with clean anime cel-shaded shadows and subtle rim light along the character's shoulders",
    "soft natural daylight with gentle atmospheric depth and clean specular highlights",
    "warm natural side-lighting casting long crisp shadows across the ground",
    "gentle natural backlight from the sky with clean balanced exposure and soft silhouette edge",
    "clear outdoor illumination with rich vibrant anime background colors and natural contrast",
    "soft natural reflections from sky and water illuminating the scenery evenly",
    "dappled natural tree-leaf shadows gently patterned across the pavement and clothing",
    "clear bright open-sky lighting with crisp horizon depth and vivid architectural detail",
    "soft directional light glancing across architecture and foliage with clean cel-shaded contrast",
    "calm atmospheric light with distant scenery softly layered in natural aerial perspective",
]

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

CAMERA_STATIONARY = [
    "slow steady push-in camera movement while the character remains firmly grounded in place",
    "smooth wide sweeping arc camera gliding steadily across the front while the character stands firmly in place",
    "gradual smooth pullback widening the view of the sky and landscape around the grounded character",
    "gentle slow vertical tilt up from the ground to the character remaining steadily in place",
    "slow smooth lateral pan revealing the expansive outdoor scenery around the stationary character",
    "steady calm tripod-like framing with subtle breathing drift while the character stays firmly planted",
]

# 強度別アクション（計48種：視覚的に明確に異なるシチュエーション中心）
# 各タプル: (action_text, is_moving, is_running)
ACTIONS_QUIET = [
    ("sits peacefully on a wooden park bench, gently closing a hardcover book on their lap and looking up at the wide sky with a calm closed-lip expression", False, False),
    ("crouches gently beside blooming wildflowers, gazing tenderly at a blossom with a warm closed-lip smile", False, False),
    ("sits relaxed on broad sunlit stone steps with elbows resting lightly on knees, gazing silently out at the distant horizon", False, False),
    ("stands firmly in place and holds one open palm up toward the sky to catch drifting petals or light with serene eyes", False, False),
    ("stands calmly with both hands clasped loosely behind their back, admiring the sweeping panoramic view in quiet stillness", False, False),
    ("crouches near the calm water's edge, watching gentle ripples shimmer across the reflective surface with a soft closed-lip expression", False, False),
    ("leans back gently against the trunk of a tall leafy tree in dappled sunlight, eyes opening slowly toward the sky", False, False),
    ("stands firmly in place and glances warmly back over one shoulder with a gentle closed-lip smile", False, False),
    ("holds a folded paper airplane gently in both hands while gazing thoughtfully out over the open vista", False, False),
    ("sits calmly on a grassy hillside with knees tucked loosely, watching fluffy clouds drift across the vast sky", False, False),
    ("stands tall in the center of the open plaza, lifting their chin gracefully toward the sky with serene eyes and gently closed lips", False, False),
    ("places one hand gently over their chest in quiet resolve while gazing steadily forward with closed lips", False, False),
    ("raises both hands slightly to frame the distant scenery as if taking a mental photograph, with a faint closed-lip smile", False, False),
    ("stands calmly at the sunlit shoreline watching gentle waves roll onto the sand in quiet contemplation", False, False),
    ("holds a clear umbrella rested lightly over one shoulder while standing calmly and gazing up at the sky", False, False),
    ("stands tall with both feet firmly planted in an iconic serene key-visual stance looking steadily toward the viewer with closed lips", False, False),
]

ACTIONS_MEDIUM = [
    ("pushes a classic bicycle gently along the scenic sunlit path while gazing quietly at the surrounding scenery", True, False),
    ("launches a white paper airplane smoothly into the open air and watches it glide upward with a soft closed-lip smile", False, False),
    ("strolls gracefully through blooming flowers, lightly brushing fingertips across the blossoms as they walk", True, False),
    ("descends a wide outdoor stone staircase at a lively easygoing pace with clear steady footsteps", True, False),
    ("walks along the sunlit sandy shoreline, stepping lightly along the edge of gentle incoming waves", True, False),
    ("twirls a clear umbrella lightly while strolling along the broad sunlit walkway with a gentle closed-lip smile", True, False),
    ("extends one hand warmly forward toward the camera in an inviting gesture while stepping gently ahead with closed lips", True, False),
    ("rises purposefully from a wooden bench and steps briskly onto the sunlit path ahead with calm resolve", True, False),
    ("walks steadily across the sunlit plaza while gently shielding their eyes from the bright sunlight with one hand", True, False),
    ("steps lightly along the sunlit walkway with an airy graceful stride and bright expressive eyes", True, False),
    ("points gracefully toward the distant horizon while strolling along the scenic overlook with a calm closed-lip smile", True, False),
    ("walks steadily forward from left to right, turning their head slightly toward the camera with a calm confident closed-lip smile", True, False),
    ("climbs up a broad outdoor stone stairway step by step, looking up steadily toward the sky at the top", True, False),
    ("pivots smoothly in a graceful half-turn in the middle of the sunlit plaza, eyes brightening with quiet determination", False, False),
    ("walks briskly along the stone cobblestone avenue carrying a small shoulder bag with natural everyday poise", True, False),
    ("releases a handful of bright petals or autumn leaves into the breeze while watching them drift with a soft closed-lip smile", False, False),
]

ACTIONS_DYNAMIC = [
    ("stands firmly planted in the open plaza as a strong breeze sweeps past, lightly steadying their hair with one hand while gazing resolutely at the distant sky", False, False),
    ("leaps gracefully into the air in a clean cinematic full-body jump against the vast open sky and lands smoothly", True, False),
    ("stands firmly grounded and raises one arm sleekly toward the open sky in a dramatic iconic anime opening silhouette pose", False, False),
    ("executes a graceful sweeping full-body turn in place on the wide sunlit plaza, hair and outfit trailing in the wind before locking a confident gaze forward", False, False),
    ("steps briskly over a sparkling shallow puddle on the sunlit plaza and lands smoothly in stride", True, False),
    ("climbs briskly up a wide outdoor stone staircase with lively athletic energy and looks back over one shoulder near the top", True, False),
    ("throws a paper airplane smoothly toward the bright sky with a sweeping dynamic arm motion and calm closed-lip smile", False, False),
    ("dashes lightly forward a few steps across the wide sunlit meadow and halts sharply to gaze out toward the sweeping horizon", True, False),
    ("turns mid-stride and reaches one hand gracefully toward the camera with bright determined eyes and closed lips", True, False),
    ("steps up onto a wide low stone platform and stands tall facing the sweeping horizon as the wind catches their hair", True, False),
    ("stands firmly on the scenic overlook, reaching one hand slowly outward toward the distant horizon as sunlight catches their fingertips", False, False),
    ("takes a bold heroic stance on the sunlit plaza with bright determined eyes facing forward and lips gently closed", False, False),
    ("jogs smoothly from left to right along the straight sunlit path with natural balanced running strides and focused eyes", True, True),
    ("jogs steadily forward along the wide scenic promenade toward the front-left of the frame with natural athletic motion", True, True),
    ("jogs briskly along the sunlit sandy beach beside gentle sparkling waves with crisp forward momentum", True, True),
    ("jogs energetically across the broad flower-lined hilltop path as birds soar across the open sky", True, True),
]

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


def _load_presets_from_markdown():
    """
    同ディレクトリの gacha_presets.md を毎回読み込み、ユーザー追加のテーマ・背景・動き・光を即反映する。
    ファイルが存在しない・項目が空のセクションは内蔵デフォルトへ安全にフォールバックする。
    """
    md_path = Path(__file__).resolve().parent / "gacha_presets.md"
    themes = dict(GLOBAL_THEMES)
    backgrounds = list(STAGE_BACKGROUNDS)
    quiet = list(ACTIONS_QUIET)
    medium = list(ACTIONS_MEDIUM)
    dynamic = list(ACTIONS_DYNAMIC)
    lights = list(LIGHT_EFFECTS)

    if not md_path.is_file():
        return themes, backgrounds, quiet, medium, dynamic, lights

    parsed_themes = {}
    parsed_bgs = []
    parsed_quiet = []
    parsed_medium = []
    parsed_dynamic = []
    parsed_lights = []

    section = None
    for raw in md_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("<!--") or line.startswith(">"):
            continue
        if line.startswith("## "):
            header = line[3:].strip().lower()
            if "theme" in header:
                section = "themes"
            elif "background" in header:
                section = "backgrounds"
            elif "quiet" in header:
                section = "quiet"
            elif "medium" in header:
                section = "medium"
            elif "dynamic" in header:
                section = "dynamic"
            elif "light" in header:
                section = "lights"
            else:
                section = None
            continue
        if not line.startswith("- "):
            continue
        item = line[2:].strip()
        if not item:
            continue

        if section == "themes":
            parts = [x.strip() for x in item.split("|")]
            if len(parts) >= 3 and parts[0] and parts[2]:
                parsed_themes[parts[0]] = {"label": parts[1] or parts[0], "prompt": parts[2]}
        elif section == "backgrounds":
            parsed_bgs.append(item)
        elif section in ("quiet", "medium", "dynamic"):
            parts = [x.strip() for x in item.split("|", 1)]
            if len(parts) == 2:
                tag = parts[0].lower()
                text = parts[1]
                is_running = (tag == "run")
                is_moving = (tag in ("move", "run"))
            else:
                text = parts[0]
                is_running = False
                is_moving = (section != "quiet")
            if text:
                entry = (text, is_moving, is_running)
                if section == "quiet":
                    parsed_quiet.append(entry)
                elif section == "medium":
                    parsed_medium.append(entry)
                else:
                    parsed_dynamic.append(entry)
        elif section == "lights":
            parsed_lights.append(item)

    if parsed_themes:
        themes = parsed_themes
    if len(parsed_bgs) >= 12:
        backgrounds = parsed_bgs
    elif parsed_bgs:
        backgrounds = parsed_bgs + [b for b in backgrounds if b not in parsed_bgs]
    if parsed_quiet:
        quiet = parsed_quiet
    if parsed_medium:
        medium = parsed_medium
    if parsed_dynamic:
        dynamic = parsed_dynamic
    if parsed_lights:
        lights = parsed_lights

    return themes, backgrounds, quiet, medium, dynamic, lights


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
        "The character remains completely silent throughout all 5 seconds with lips smoothly closed and still in every frame, expressing emotion purely through expressive eyes and graceful movement. "
        "Clean cinema-grade 2D animation frame with pure environmental backgrounds and clear open scenery."
    )
    if prompt_format == "compact_en":
        return (
            f"2D anime opening animation, high-budget cel-shaded anime art style, silent closed-lip performance. "
            f"Framing: {shot_text}. "
            f"<Subject 1> ({char_line}) {action} in {background}. "
            f"{light_fx}. Camera: {camera}. Global atmosphere: {theme_prompt}. "
            f"Smooth 24fps anime motion, clean lineart, vibrant natural colors. {strict_rules}"
        )

    return (
        "subject_definitions:\n"
        f"<Subject 1> is {char_line}, maintaining a silent closed-lip expression with smoothly sealed still lips throughout the entire shot.\n"
        f"<Subject 2> is {background}, rendered as a single continuous open outdoor location in vibrant high-budget 2D anime art style.\n\n"
        "summary:\n"
        f"A silent 5-second 2D anime opening sequence clip ({shot_text}) featuring <Subject 1> from <Picture 1> in <Subject 2>, "
        "strictly maintaining the character's exact hairstyle, hair length, facial features, outfit, and completely still closed lips throughout.\n\n"
        "retention_analysis:\n"
        "<Subject 1> fully preserves the exact facial features, eye color, hairstyle, hair length, hair silhouette, body proportions, complete outfit, and calmly closed still mouth from <Picture 1> consistently across every frame.\n\n"
        "detailed_description:\n"
        f"[Shot 1] (0.0s-5.0s) High-budget 2D anime opening animation, clean cel-shaded anime art style, crisp lineart, vibrant natural colors. "
        f"Shot composition: {shot_text}. "
        f"In <Subject 2>, <Subject 1> {action}, keeping their mouth smoothly closed and completely still throughout. "
        f"Lighting and atmosphere: {theme_prompt}; {light_fx}. "
        f"Camera movement: {camera}. "
        f"Fluid natural 24fps anime motion, consistent anatomy. {strict_rules}\n\n"
        "overall_soundscape:\n"
        "Pure wordless outdoor wind and gentle distant natural scenery ambience, complete vocal silence.\n\n"
        "non_diegetic_music:\n"
        "Pure wordless ambient hush."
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
        themes_dict, bg_list, quiet_list, medium_list, dynamic_list, light_list = _load_presets_from_markdown()

        if theme_mode == "random" or theme_mode not in themes_dict:
            theme_key = rng.choice(list(themes_dict.keys()))
        else:
            theme_key = theme_mode
        theme = themes_dict[theme_key]

        backgrounds = list(bg_list)
        rng.shuffle(backgrounds)

        quiet_pool = list(quiet_list)
        medium_pool = list(medium_list)
        dynamic_pool = list(dynamic_list)
        rng.shuffle(quiet_pool)
        rng.shuffle(medium_pool)
        rng.shuffle(dynamic_pool)
        pool_map = {"quiet": quiet_pool, "medium": medium_pool, "dynamic": dynamic_pool}

        shots = list(SHOT_COMPOSITIONS)
        rng.shuffle(shots)
        for idx, (_, intensity) in enumerate(SCENE_INTENSITIES):
            if intensity == "dynamic" and not shots[idx]["allow_dynamic"]:
                for j, (_, other_int) in enumerate(SCENE_INTENSITIES):
                    if other_int != "dynamic" and shots[j]["allow_dynamic"]:
                        shots[idx], shots[j] = shots[j], shots[idx]
                        break

        scenes = []
        summary_lines = [f"Seed: {seed}", f"Global Theme: {theme['label']}", ""]
        running_count = 0
        max_running = 2

        for idx, (part_name, intensity) in enumerate(SCENE_INTENSITIES):
            pool = pool_map[intensity]
            picked = None
            while pool:
                cand = pool.pop()
                if cand[2] and running_count >= max_running:
                    continue
                picked = cand
                break
            if picked is None:
                picked = dynamic_list[0]
            action, is_moving, is_running = picked
            if is_running:
                running_count += 1

            bg = backgrounds[idx % len(backgrounds)]
            shot = shots[idx]
            fx = rng.choice(light_list)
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
            move_tag = "run" if is_running else ("move" if is_moving else "stay")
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


class AnimeOP_StageConditioningGate:
    """
    全12シーンの MiniMaxH3ReferenceToVideo（Text Encoder 15GB）を先にまとめて完了させ、
    その直後に Text Encoder をアンロードしてから 12シーン連続の H3 推論へ渡すステージ分離ゲート。
    毎シーンの 15GB+20GB キャッシュ押し出し（SSD再読み込み）を防ぎ、I/Oと実行時間を大幅に削減する。
    """

    CATEGORY = "AnimeOP"
    FUNCTION = "stage_and_purge"
    RETURN_TYPES = tuple(["CONDITIONING"] * 12)
    RETURN_NAMES = tuple([f"cond_{i:02d}" for i in range(1, 13)])

    @classmethod
    def INPUT_TYPES(cls):
        req = {f"cond_{i:02d}": ("CONDITIONING",) for i in range(1, 13)}
        req["unload_models"] = ("BOOLEAN", {"default": True})
        req["free_cache"] = ("BOOLEAN", {"default": True})
        return {
            "required": req,
            "optional": {
                "label": ("STRING", {"default": "After 12x TextEncode -> Before H3"}),
            },
        }

    def stage_and_purge(
        self,
        cond_01, cond_02, cond_03, cond_04, cond_05, cond_06,
        cond_07, cond_08, cond_09, cond_10, cond_11, cond_12,
        unload_models=True,
        free_cache=True,
        label="After 12x TextEncode -> Before H3",
    ):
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
        print(
            f"[AnimeOP_StageConditioningGate:{label}] BEFORE: {before} -> AFTER: {after}",
            flush=True,
        )
        return (
            cond_01, cond_02, cond_03, cond_04, cond_05, cond_06,
            cond_07, cond_08, cond_09, cond_10, cond_11, cond_12,
        )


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


class AnimeOP_GlobalSeed:
    """
    非負整数のみを出力する全体シードノード。
    ComfyUI標準の PrimitiveInt は min が負値のため randomize でマイナスが出ることがあるが、
    本ノードは min=0, max=0x1FFFFFFFFFFFFF (JS安全整数上限) を固定してマイナスシードを完全に防ぐ。
    """

    CATEGORY = "AnimeOP"
    FUNCTION = "get_seed"
    RETURN_TYPES = ("INT",)
    RETURN_NAMES = ("seed",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "seed": (
                    "INT",
                    {
                        "default": 618429,
                        "min": 0,
                        "max": 0x1FFFFFFFFFFFFF,
                        "control_after_generate": True,
                    },
                ),
            }
        }

    def get_seed(self, seed):
        return (max(0, int(seed)),)


class AnimeOP_SeedSplit:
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


def _expand_abc_bars(bar_line: str) -> list[str]:
    """'Z4|' や 'Z|a|b|' のような YuE2 ABC 小節行を 1小節ずつのリストへ展開する。"""
    import re
    raw_bars = [b.strip() for b in bar_line.strip().split("|") if b.strip()]
    expanded = []
    for b in raw_bars:
        m = re.fullmatch(r"Z(\d*)", b)
        if m:
            cnt = int(m.group(1)) if m.group(1) else 1
            expanded.extend(["Z"] * cnt)
        else:
            expanded.append(b)
    return expanded


def _trim_abc_section(section_lines: list[str], max_bars: int) -> list[str]:
    """
    % intro や % outro セクションの V: Vocal / V: Ins ブロックから
    先頭 max_bars 小節だけを残し、両ボイスの小節数を厳密に一致させて返す。
    max_bars <= 0 の場合は空リスト（セクション自体を削除）を返す。
    """
    if max_bars <= 0:
        return []

    vocal_bars = []
    ins_bars = []
    cur_voice = None
    for line in section_lines[1:]:
        s = line.strip()
        if not s:
            continue
        if s.startswith("V:"):
            vname = s[2:].strip()
            if vname.startswith("Vocal"):
                cur_voice = "Vocal"
            elif vname.startswith("Ins"):
                cur_voice = "Ins"
            else:
                cur_voice = None
            continue
        if cur_voice == "Vocal":
            vocal_bars.extend(_expand_abc_bars(s))
        elif cur_voice == "Ins":
            ins_bars.extend(_expand_abc_bars(s))

    # 両ボイスの長さを揃え、先頭の完全無音 'Z' 単独小節を飛ばしてから max_bars を切り出す
    total = min(len(vocal_bars), len(ins_bars))
    if total == 0:
        return section_lines

    start = 0
    while start < total and vocal_bars[start] == "Z" and ins_bars[start] == "Z":
        start += 1
    end = min(total, start + max_bars)
    v_keep = vocal_bars[start:end]
    i_keep = ins_bars[start:end]
    if not v_keep:
        return []

    out = [section_lines[0]]
    for i in range(0, len(v_keep), 4):
        v_chunk = v_keep[i:i + 4]
        i_chunk = i_keep[i:i + 4]
        out.append("V: Vocal")
        out.append("|".join(v_chunk) + "|")
        out.append("V: Ins")
        out.append("|".join(i_chunk) + "|")
    return out


def _count_abc_section_bars(section_lines: list[str]) -> int:
    vocal_bars = []
    ins_bars = []
    cur_voice = None
    for line in section_lines[1:]:
        s = line.strip()
        if not s:
            continue
        if s.startswith("V:"):
            vname = s[2:].strip()
            if vname.startswith("Vocal"):
                cur_voice = "Vocal"
            elif vname.startswith("Ins"):
                cur_voice = "Ins"
            else:
                cur_voice = None
            continue
        if cur_voice == "Vocal":
            vocal_bars.extend(_expand_abc_bars(s))
        elif cur_voice == "Ins":
            ins_bars.extend(_expand_abc_bars(s))
    return min(len(vocal_bars), len(ins_bars))


def _parse_abc_sec_per_bar(header_lines: list[str]) -> tuple[float, float]:
    import re
    bpm = 175.0
    beats_per_bar = 4.0
    for line in header_lines:
        s = line.strip()
        m_q = re.match(r"Q:\s*(?:(\d+)/(\d+)\s*=\s*)?(\d+(?:\.\d+)?)", s)
        if m_q:
            q_num = float(m_q.group(1)) if m_q.group(1) else 1.0
            q_den = float(m_q.group(2)) if m_q.group(2) else 4.0
            q_bpm = float(m_q.group(3))
            if q_bpm > 20.0:
                bpm = q_bpm * (q_num / q_den) * 4.0
        m_m = re.match(r"M:\s*(\d+)\s*/\s*(\d+)", s)
        if m_m:
            num = float(m_m.group(1))
            den = float(m_m.group(2))
            if den > 0:
                beats_per_bar = num * (4.0 / den)
    sec_per_bar = beats_per_bar * 60.0 / max(bpm, 40.0)
    return bpm, sec_per_bar


class AnimeOP_TrimYuE2Score:
    """
    YuE2 が自動生成した ABC 楽譜の % intro（長い歌無し前奏）・% outro および
    BPM から算出した総小節数上限へ自動トリムするノード。
    FL_YuE2_Plan(1) -> AnimeOP_TrimYuE2Score -> FL_YuE2_Plan(2) -> FL_YuE2_Render
    と繋ぐことで、即ボーカル開始と 60秒枠内での自然な収まりを構造的に保証する。
    """

    CATEGORY = "AnimeOP"
    FUNCTION = "trim"
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("trimmed_score_abc",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "score_abc": ("STRING", {"forceInput": True}),
                "max_intro_bars": ("INT", {"default": 2, "min": 0, "max": 8}),
                "max_outro_bars": ("INT", {"default": 4, "min": 1, "max": 16}),
            },
            "optional": {
                "target_max_sec": ("FLOAT", {"default": 57.0, "min": 25.0, "max": 90.0, "step": 1.0}),
            },
        }

    def trim(self, score_abc, max_intro_bars=2, max_outro_bars=4, target_max_sec=57.0):
        if not score_abc or not score_abc.strip():
            return (score_abc,)

        lines = score_abc.splitlines()
        header = []
        sections = []
        cur = None
        for line in lines:
            if line.strip().startswith("%"):
                if cur is not None:
                    sections.append(cur)
                cur = [line]
            else:
                if cur is None:
                    header.append(line)
                else:
                    cur.append(line)
        if cur is not None:
            sections.append(cur)

        if not sections:
            return (score_abc,)

        bpm, sec_per_bar = _parse_abc_sec_per_bar(header)
        max_total_bars = max(16, int(float(target_max_sec) / sec_per_bar))

        trimmed_sections = []
        for sec in sections:
            tag = sec[0].strip().lower()
            if tag.startswith("% intro"):
                t = _trim_abc_section(sec, int(max_intro_bars))
                if t:
                    trimmed_sections.append(t)
            elif tag.startswith("% outro"):
                t = _trim_abc_section(sec, int(max_outro_bars))
                if t:
                    trimmed_sections.append(t)
            else:
                trimmed_sections.append(sec)

        bar_counts = [_count_abc_section_bars(s) for s in trimmed_sections]
        orig_total_bars = sum(_count_abc_section_bars(s) for s in sections)

        def _total_bars():
            return sum(bar_counts)

        if _total_bars() > max_total_bars:
            for idx, sec in enumerate(trimmed_sections):
                if _total_bars() <= max_total_bars:
                    break
                if sec[0].strip().lower().startswith("% outro") and bar_counts[idx] > 2:
                    trimmed_sections[idx] = _trim_abc_section(sec, 2)
                    bar_counts[idx] = _count_abc_section_bars(trimmed_sections[idx])

            while _total_bars() > max_total_bars:
                candidates = [
                    (bar_counts[idx], idx)
                    for idx, sec in enumerate(trimmed_sections)
                    if "chorus" in sec[0].strip().lower() and bar_counts[idx] >= 12
                ]
                if not candidates:
                    break
                candidates.sort(reverse=True)
                _, idx = candidates[0]
                new_bars = max(8, bar_counts[idx] - 4)
                trimmed_sections[idx] = _trim_abc_section(trimmed_sections[idx], new_bars)
                bar_counts[idx] = _count_abc_section_bars(trimmed_sections[idx])

            while _total_bars() > max_total_bars:
                candidates = [
                    (bar_counts[idx], idx)
                    for idx, sec in enumerate(trimmed_sections)
                    if not sec[0].strip().lower().startswith(("% intro", "% outro")) and bar_counts[idx] >= 12
                ]
                if not candidates:
                    break
                candidates.sort(reverse=True)
                _, idx = candidates[0]
                new_bars = max(8, bar_counts[idx] - 4)
                trimmed_sections[idx] = _trim_abc_section(trimmed_sections[idx], new_bars)
                bar_counts[idx] = _count_abc_section_bars(trimmed_sections[idx])

        out_lines = list(header)
        for sec in trimmed_sections:
            out_lines.extend(sec)

        result = "\n".join(out_lines) + "\n"
        est_sec = _total_bars() * sec_per_bar
        print(
            f"[AnimeOP_TrimYuE2Score] BPM={bpm:.0f} target<={target_max_sec:.0f}s "
            f"(bars: {orig_total_bars} -> {_total_bars()}, est={est_sec:.1f}s, chars: {len(score_abc)} -> {len(result)})",
            flush=True,
        )
        return (result,)


NODE_CLASS_MAPPINGS = {
    "AnimeOP_GlobalSeed": AnimeOP_GlobalSeed,
    "AnimeOP_PromptGacha": AnimeOP_PromptGacha,
    "AnimeOP_SeedSplit": AnimeOP_SeedSplit,
    "AnimeOP_TrimYuE2Score": AnimeOP_TrimYuE2Score,
    "AnimeOP_PurgeMemory": AnimeOP_PurgeMemory,
    "AnimeOP_StageConditioningGate": AnimeOP_StageConditioningGate,
    "AnimeOP_SaveSceneClip": AnimeOP_SaveSceneClip,
    "AnimeOP_JoinSceneClips": AnimeOP_JoinSceneClips,
    "AnimeOP_LoadAudioPath": AnimeOP_LoadAudioPath,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "AnimeOP_GlobalSeed": "AnimeOP · Global Seed / 全体シード",
    "AnimeOP_PromptGacha": "AnimeOP · Prompt Gacha / プロンプトガチャ",
    "AnimeOP_SeedSplit": "AnimeOP · Seed Split / シード分岐",
    "AnimeOP_TrimYuE2Score": "AnimeOP · Trim YuE2 Intro / イントロ短縮",
    "AnimeOP_PurgeMemory": "AnimeOP · Purge Memory / メモリ解放",
    "AnimeOP_StageConditioningGate": "AnimeOP · Stage Cond Gate / 一括エンコード分離",
    "AnimeOP_SaveSceneClip": "AnimeOP · Save Scene / シーン保存",
    "AnimeOP_JoinSceneClips": "AnimeOP · Join Video / 動画結合",
    "AnimeOP_LoadAudioPath": "AnimeOP · Load Audio / 音声読込",
}


def _ensure_example_character_in_input():
    """初回起動時に同梱の assets/example_character.webp を ComfyUI/input/ へ自動配置する（既存ファイルは上書きしない）。"""
    try:
        src = Path(__file__).resolve().parent / "assets" / "example_character.webp"
        if not src.is_file():
            return
        in_dir = Path(folder_paths.get_input_directory())
        in_dir.mkdir(parents=True, exist_ok=True)
        dst = in_dir / "example_character.webp"
        if not dst.exists():
            shutil.copy2(src, dst)
    except Exception:
        pass


_ensure_example_character_in_input()
