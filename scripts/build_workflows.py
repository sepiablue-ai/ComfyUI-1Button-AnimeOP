import json
from pathlib import Path

DEFAULT_STYLE = (
    "Japanese anime pop-rock, short TV-size anime opening song, immediate vocal entry from bar 1, "
    "clear bright female vocal, energetic and emotional, 176 BPM, major key, punchy live drums, "
    "crunchy melodic twin electric guitars, sparkling synth arpeggios, driving bassline, "
    "compact upbeat verse, soaring anthemic chorus, tight crisp resolved ending."
)
DEFAULT_LYRICS = (
    "[Verse]\n"
    "放課後のチャイムが 夕焼けを染めてく\n"
    "ポケットの合鍵 握りしめ駆け出す\n\n"
    "[Chorus]\n"
    "光れセカイ まだ見ぬ季節の向こうへ\n"
    "君と笑う今日が 奇跡に変わってゆく\n\n"
    "[Outro]\n"
    "終わらない物語へ"
)
DEFAULT_CHAR_DESC = (
    "the exact same 2D anime character shown in <Picture 1>, "
    "strictly preserving their exact face, eyes, hairstyle, hair length, hair silhouette, body proportions, and complete outfit consistently"
)
DEFAULT_SEED = 618429
DEFAULT_IMAGE = "example_character.webp"
WIDTH = 1024
HEIGHT = 576
LENGTH = 124
TARGET_FRAMES = 120
FPS = 24.0

SUBGRAPH_ID = "a1b2c3d4-1b01-4a9e-9f01-112233445566"


def build_api_workflow(include_yue2: bool, audio_path: str = "", run_tag: str = "anime_op_1min", out_prefix: str = "AnimeOP/anime_op_1min"):
    """API形式のワークフローを構築する。"""
    p = {}

    p["1"] = {"class_type": "LoadImage", "inputs": {"image": DEFAULT_IMAGE}}
    p["2"] = {"class_type": "AnimeOP_GlobalSeed", "inputs": {"seed": DEFAULT_SEED}}
    p["3"] = {"class_type": "PrimitiveStringMultiline", "inputs": {"value": DEFAULT_LYRICS}}
    p["4"] = {"class_type": "PrimitiveStringMultiline", "inputs": {"value": DEFAULT_STYLE}}

    if include_yue2:
        p["10"] = {"class_type": "FL_YuE2_ModelLoader", "inputs": {"download_missing": True}}
        p["11"] = {
            "class_type": "FL_YuE2_Plan",
            "inputs": {
                "music_model": ["10", 0],
                "style": ["4", 0],
                "lyrics": ["3", 0],
                "planning": "full",
                "seed": ["2", 0],
            },
        }
        p["15"] = {
            "class_type": "AnimeOP_TrimYuE2Score",
            "inputs": {
                "score_abc": ["11", 1],
                "max_intro_bars": 2,
                "max_outro_bars": 4,
                "target_max_sec": 57.0,
            },
        }
        p["16"] = {
            "class_type": "FL_YuE2_Plan",
            "inputs": {
                "music_model": ["10", 0],
                "style": ["4", 0],
                "lyrics": ["3", 0],
                "planning": "full",
                "seed": ["2", 0],
                "score_abc": ["15", 0],
            },
        }
        p["12"] = {
            "class_type": "FL_YuE2_Render",
            "inputs": {
                "music_model": ["10", 0],
                "composition": ["16", 0],
                "max_duration": 60,
                "acoustic_steps": 32,
                "temperature": 1.0,
                "top_p": 0.95,
                "top_k": 100,
                "repetition_penalty": 1.2,
                "guidance": 1.0,
            },
        }
        p["13"] = {
            "class_type": "FL_YuE2_Decode",
            "inputs": {
                "audio_decoder": ["10", 1],
                "music_latents": ["12", 0],
                "tile_frames": 256,
            },
        }
        p["14"] = {
            "class_type": "SaveAudio",
            "inputs": {
                "audio": ["13", 0],
                "filename_prefix": f"{out_prefix}_music",
            },
        }
        audio_source = ["13", 0]
    else:
        p["10"] = {
            "class_type": "AnimeOP_LoadAudioPath",
            "inputs": {"file_path": audio_path},
        }
        audio_source = ["10", 0]

    p["20"] = {
        "class_type": "AnimeOP_PurgeMemory",
        "inputs": {
            "audio": audio_source,
            "image": ["1", 0],
            "unload_models": True,
            "free_cache": True,
            "label": "After YuE2 -> Before H3",
        },
    }

    p["30"] = {
        "class_type": "AnimeOP_PromptGacha",
        "inputs": {
            "seed": ["2", 0],
            "theme_mode": "random",
            "prompt_format": "ref2va_structured",
            "character_desc": DEFAULT_CHAR_DESC,
        },
    }
    p["31"] = {
        "class_type": "AnimeOP_SeedSplit",
        "inputs": {"seed": ["2", 0]},
    }

    p["40"] = {
        "class_type": "UNETLoader",
        "inputs": {
            "unet_name": "minimax_h3_ref2va_pruned_int8_convrot.safetensors",
            "weight_dtype": "default",
        },
    }
    p["41"] = {
        "class_type": "Load LakonLab Adapter",
        "inputs": {
            "model": ["40", 0],
            "adapter_name": "pi_h3_2step_dwd_adapter_int8_convrot.safetensors",
            "adapter_strength": 1.0,
        },
    }
    p["42"] = {
        "class_type": "MiniMaxH3SigmaShift",
        "inputs": {
            "model": ["41", 0],
            "shift_video": 12,
            "shift_audio": 3,
        },
    }
    p["43"] = {
        "class_type": "MiniMaxLowVRAMAttention",
        "inputs": {
            "model": ["42", 0],
            "head_chunks": 4,
        },
    }
    p["44"] = {
        "class_type": "MiniMaxChunkFeedForward",
        "inputs": {
            "model": ["43", 0],
            "chunks": 2,
            "seq_threshold": 4096,
        },
    }
    p["45"] = {
        "class_type": "CLIPLoader",
        "inputs": {
            "clip_name": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
            "type": "minimax",
            "device": "default",
        },
    }
    p["46"] = {
        "class_type": "VAELoader",
        "inputs": {"vae_name": "minimax_h3_video_vae_int8_convrot.safetensors"},
    }
    p["47"] = {
        "class_type": "VAELoader",
        "inputs": {"vae_name": "minimax_h3_audio_vae_fp32.safetensors"},
    }
    p["48"] = {
        "class_type": "KSamplerSelect",
        "inputs": {"sampler_name": "euler"},
    }
    p["49"] = {
        "class_type": "pi-Flow Scheduler",
        "inputs": {
            "model": ["44", 0],
            "steps": 2,
            "min_raw_t": 0.0,
            "max_raw_t": 0.93,
            "final_step_size_scale": 0.6,
        },
    }

    gate_image_root = ["20", 1]
    prev_gate_image = gate_image_root
    prev_clip_path = None
    clip_refs = {}

    stage_gate_inputs = {
        "unload_models": True,
        "free_cache": True,
        "label": "After 12x TextEncode -> Before H3",
    }

    for i in range(1, 13):
        base = 100 + (i - 1) * 10
        nid_cond = str(base + 0)
        nid_noise = str(base + 1)
        nid_guider = str(base + 2)
        nid_sampler = str(base + 3)
        nid_decode = str(base + 4)
        nid_save = str(base + 5)

        p[nid_cond] = {
            "class_type": "MiniMaxH3ReferenceToVideo",
            "inputs": {
                "clip": ["45", 0],
                "vae": ["46", 0],
                "audio_vae": ["47", 0],
                "prompt": ["30", i],
                "width": WIDTH,
                "height": HEIGHT,
                "length": LENGTH,
                "ref_image_size": "match",
                "ref_images.ref_image_0": gate_image_root,
            },
        }
        stage_gate_inputs[f"cond_{i:02d}"] = [nid_cond, 0]

        p[nid_noise] = {
            "class_type": "RandomNoise",
            "inputs": {"noise_seed": ["31", i - 1]},
        }
        p[nid_guider] = {
            "class_type": "BasicGuider",
            "inputs": {
                "model": ["44", 0],
                "conditioning": ["50", i - 1],
            },
        }
        p[nid_sampler] = {
            "class_type": "SamplerCustomAdvanced",
            "inputs": {
                "noise": [nid_noise, 0],
                "guider": [nid_guider, 0],
                "sampler": ["48", 0],
                "sigmas": ["49", 0],
                "latent_image": [nid_cond, 1],
            },
        }
        p[nid_decode] = {
            "class_type": "DWD Decode",
            "inputs": {"samples": [nid_sampler, 0]},
        }
        save_inputs = {
            "images": [nid_decode, 0],
            "gate_image": prev_gate_image,
            "scene_index": i,
            "fps": FPS,
            "target_frames": TARGET_FRAMES,
            "run_tag": run_tag,
        }
        if prev_clip_path is not None:
            save_inputs["prev_clip_path"] = prev_clip_path
        p[nid_save] = {
            "class_type": "AnimeOP_SaveSceneClip",
            "inputs": save_inputs,
        }

        prev_clip_path = [nid_save, 0]
        prev_gate_image = [nid_save, 1]
        clip_refs[f"clip_{i:02d}"] = [nid_save, 0]

    p["50"] = {
        "class_type": "AnimeOP_StageConditioningGate",
        "inputs": stage_gate_inputs,
    }

    join_inputs = {
        "audio": ["20", 0],
        "filename_prefix": out_prefix,
        "fps": FPS,
        "audio_fade_out_sec": 1.5,
        "sync_to_audio_duration": True,
    }
    join_inputs.update(clip_refs)
    p["300"] = {
        "class_type": "AnimeOP_JoinSceneClips",
        "inputs": join_inputs,
    }
    return p


def _build_engine_subgraph():
    """内部の全パイプライン（YuE2 -> メモリ解放 -> ガチャ -> 12シーンH3 -> 結合）を1つのComfyUIネイティブSubgraphにまとめる。"""
    nodes = []
    links = []
    link_id = 0
    node_map = {}

    sg_inputs = [
        {"id": "in-char-img-0001", "name": "character_image", "localized_name": "character_image", "type": "IMAGE", "linkIds": [], "pos": [24, 24]},
        {"id": "in-seed-val-0002", "name": "seed", "localized_name": "seed", "type": "INT", "linkIds": [], "pos": [24, 48]},
        {"id": "in-lyrics-0003", "name": "lyrics", "localized_name": "lyrics", "type": "STRING", "linkIds": [], "pos": [24, 72]},
        {"id": "in-style-0004", "name": "music_style", "localized_name": "music_style", "type": "STRING", "linkIds": [], "pos": [24, 96]},
    ]
    sg_outputs = [
        {"id": "out-video-0001", "name": "video", "localized_name": "video", "label": "video", "type": "VIDEO", "linkIds": [], "pos": [24, 24]},
        {"id": "out-audio-0002", "name": "audio", "localized_name": "audio", "label": "music_audio", "type": "AUDIO", "linkIds": [], "pos": [24, 48]},
    ]

    def add_node(nid, ntype, pos, size, title=None, inputs=None, outputs=None, widgets=None, color=None, bgcolor=None):
        node = {
            "id": nid,
            "type": ntype,
            "pos": pos,
            "size": size,
            "flags": {},
            "order": len(nodes),
            "mode": 0,
            "inputs": inputs or [],
            "outputs": outputs or [],
            "properties": {"Node name for S&R": ntype},
        }
        if title:
            node["title"] = title
        if widgets is not None:
            node["widgets_values"] = widgets
        if color:
            node["color"] = color
        if bgcolor:
            node["bgcolor"] = bgcolor
        nodes.append(node)
        node_map[nid] = node
        return node

    def connect(src_id, src_slot, dst_id, dst_slot_name, dtype):
        nonlocal link_id
        link_id += 1
        lid = link_id

        if dst_id == -20:
            # Output boundary of subgraph (dst_slot_name is int index)
            dst_slot_idx = int(dst_slot_name)
            sg_outputs[dst_slot_idx]["linkIds"].append(lid)
        else:
            dst = node_map[dst_id]
            dst_slot_idx = None
            for idx, inp in enumerate(dst["inputs"]):
                if inp["name"] == dst_slot_name:
                    inp["link"] = lid
                    dst_slot_idx = idx
                    break
            if dst_slot_idx is None:
                raise ValueError(f"Input slot '{dst_slot_name}' not found on node {dst_id} ({dst['type']})")

        if src_id == -10:
            sg_inputs[src_slot]["linkIds"].append(lid)
        else:
            src = node_map[src_id]
            while len(src["outputs"]) <= src_slot:
                src["outputs"].append({"name": "", "type": dtype, "links": []})
            if src["outputs"][src_slot]["links"] is None:
                src["outputs"][src_slot]["links"] = []
            src["outputs"][src_slot]["links"].append(lid)

        links.append({
            "id": lid,
            "origin_id": src_id,
            "origin_slot": src_slot,
            "target_id": dst_id,
            "target_slot": dst_slot_idx,
            "type": dtype,
        })
        return lid

    # Step 1: YuE2
    add_node(
        10, "FL_YuE2_ModelLoader", [200, 80], [280, 90],
        title="YuE2 Load Models",
        inputs=[{"name": "download_missing", "type": "BOOLEAN", "widget": {"name": "download_missing"}, "link": None}],
        outputs=[
            {"name": "music_model", "type": "YUE2_MODEL", "links": []},
            {"name": "audio_decoder", "type": "YUE2_VAE", "links": []},
        ],
        widgets=[True],
    )
    add_node(
        11, "FL_YuE2_Plan", [200, 210], [320, 200],
        title="YuE2 Compose (1: Draft)",
        inputs=[
            {"name": "music_model", "type": "YUE2_MODEL", "link": None},
            {"name": "style", "type": "STRING", "widget": {"name": "style"}, "link": None},
            {"name": "lyrics", "type": "STRING", "widget": {"name": "lyrics"}, "link": None},
            {"name": "planning", "type": "COMBO", "widget": {"name": "planning"}, "link": None},
            {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
            {"name": "score_abc", "type": "STRING", "shape": 7, "widget": {"name": "score_abc"}, "link": None},
        ],
        outputs=[
            {"name": "composition", "type": "YUE2_PLAN", "links": []},
            {"name": "score_abc", "type": "STRING", "links": []},
        ],
        widgets=[DEFAULT_STYLE, DEFAULT_LYRICS, "full", DEFAULT_SEED, "fixed", ""],
    )
    add_node(
        15, "AnimeOP_TrimYuE2Score", [560, 80], [280, 110],
        title="Trim YuE2 Intro & Duration",
        inputs=[
            {"name": "score_abc", "type": "STRING", "link": None},
            {"name": "max_intro_bars", "type": "INT", "widget": {"name": "max_intro_bars"}, "link": None},
            {"name": "max_outro_bars", "type": "INT", "widget": {"name": "max_outro_bars"}, "link": None},
            {"name": "target_max_sec", "type": "FLOAT", "shape": 7, "widget": {"name": "target_max_sec"}, "link": None},
        ],
        outputs=[{"name": "trimmed_score_abc", "type": "STRING", "links": []}],
        widgets=[2, 4, 57.0],
    )
    add_node(
        16, "FL_YuE2_Plan", [560, 230], [320, 200],
        title="YuE2 Compose (2: Trimmed)",
        inputs=[
            {"name": "music_model", "type": "YUE2_MODEL", "link": None},
            {"name": "style", "type": "STRING", "widget": {"name": "style"}, "link": None},
            {"name": "lyrics", "type": "STRING", "widget": {"name": "lyrics"}, "link": None},
            {"name": "planning", "type": "COMBO", "widget": {"name": "planning"}, "link": None},
            {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
            {"name": "score_abc", "type": "STRING", "shape": 7, "widget": {"name": "score_abc"}, "link": None},
        ],
        outputs=[
            {"name": "composition", "type": "YUE2_PLAN", "links": []},
            {"name": "score_abc", "type": "STRING", "links": []},
        ],
        widgets=[DEFAULT_STYLE, DEFAULT_LYRICS, "full", DEFAULT_SEED, "fixed", ""],
    )
    add_node(
        12, "FL_YuE2_Render", [920, 210], [300, 240],
        title="YuE2 Render Music",
        inputs=[
            {"name": "music_model", "type": "YUE2_MODEL", "link": None},
            {"name": "composition", "type": "YUE2_PLAN", "link": None},
            {"name": "max_duration", "type": "INT", "widget": {"name": "max_duration"}, "link": None},
            {"name": "acoustic_steps", "type": "INT", "widget": {"name": "acoustic_steps"}, "link": None},
            {"name": "temperature", "type": "FLOAT", "shape": 7, "widget": {"name": "temperature"}, "link": None},
            {"name": "top_p", "type": "FLOAT", "shape": 7, "widget": {"name": "top_p"}, "link": None},
            {"name": "top_k", "type": "INT", "shape": 7, "widget": {"name": "top_k"}, "link": None},
            {"name": "repetition_penalty", "type": "FLOAT", "shape": 7, "widget": {"name": "repetition_penalty"}, "link": None},
            {"name": "guidance", "type": "FLOAT", "shape": 7, "widget": {"name": "guidance"}, "link": None},
        ],
        outputs=[{"name": "music_latents", "type": "YUE2_LATENTS", "links": []}],
        widgets=[60, 32, 1.0, 0.95, 100, 1.2, 1.0],
    )
    add_node(
        13, "FL_YuE2_Decode", [1260, 210], [280, 100],
        title="YuE2 Decode Audio",
        inputs=[
            {"name": "audio_decoder", "type": "YUE2_VAE", "link": None},
            {"name": "music_latents", "type": "YUE2_LATENTS", "link": None},
            {"name": "tile_frames", "type": "INT", "widget": {"name": "tile_frames"}, "link": None},
        ],
        outputs=[{"name": "audio", "type": "AUDIO", "links": []}],
        widgets=[256],
    )
    add_node(
        14, "SaveAudio", [1260, 360], [280, 120],
        title="Save Generated Music",
        inputs=[
            {"name": "audio", "type": "AUDIO", "link": None},
            {"name": "filename_prefix", "type": "STRING", "widget": {"name": "filename_prefix"}, "link": None},
        ],
        outputs=[],
        widgets=["AnimeOP/anime_op_1min_music"],
    )

    # Step 2: Purge Memory Gate
    add_node(
        20, "AnimeOP_PurgeMemory", [1600, 210], [340, 160],
        title="Step 2: Purge Memory & Gate (YuE2 -> H3)",
        inputs=[
            {"name": "audio", "type": "AUDIO", "link": None},
            {"name": "image", "type": "IMAGE", "link": None},
            {"name": "unload_models", "type": "BOOLEAN", "widget": {"name": "unload_models"}, "link": None},
            {"name": "free_cache", "type": "BOOLEAN", "widget": {"name": "free_cache"}, "link": None},
            {"name": "label", "type": "STRING", "shape": 7, "widget": {"name": "label"}, "link": None},
        ],
        outputs=[
            {"name": "audio", "type": "AUDIO", "links": []},
            {"name": "gate_image", "type": "IMAGE", "links": []},
            {"name": "memory_log", "type": "STRING", "links": []},
        ],
        widgets=[True, True, "After YuE2 -> Before H3"],
        color="#432", bgcolor="#653",
    )

    # Step 3: 2-Layer Gacha & Seed Split
    add_node(
        30, "AnimeOP_PromptGacha", [200, 560], [380, 420],
        title="Step 3: 2-Layer Prompt Gacha (12 Scenes)",
        inputs=[
            {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
            {"name": "theme_mode", "type": "COMBO", "widget": {"name": "theme_mode"}, "link": None},
            {"name": "prompt_format", "type": "COMBO", "widget": {"name": "prompt_format"}, "link": None},
            {"name": "character_desc", "type": "STRING", "widget": {"name": "character_desc"}, "link": None},
        ],
        outputs=(
            [{"name": "theme_label", "type": "STRING", "links": []}]
            + [{"name": f"scene_{i:02d}", "type": "STRING", "links": []} for i in range(1, 13)]
            + [{"name": "summary", "type": "STRING", "links": []}]
        ),
        widgets=[DEFAULT_SEED, "fixed", "random", "ref2va_structured", DEFAULT_CHAR_DESC],
        color="#223", bgcolor="#335",
    )
    add_node(
        31, "AnimeOP_SeedSplit", [620, 560], [240, 290],
        title="12-Scene Seed Split",
        inputs=[{"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None}],
        outputs=[{"name": f"seed_{i:02d}", "type": "INT", "links": []} for i in range(1, 13)],
        widgets=[DEFAULT_SEED, "fixed"],
        color="#223", bgcolor="#335",
    )

    # Step 4a: H3 Ref2VA + pi-H3 2-step DWD
    add_node(
        40, "UNETLoader", [920, 560], [340, 82],
        title="MiniMax H3 Ref2VA (INT8 ConvRot)",
        inputs=[
            {"name": "unet_name", "type": "COMBO", "widget": {"name": "unet_name"}, "link": None},
            {"name": "weight_dtype", "type": "COMBO", "widget": {"name": "weight_dtype"}, "link": None},
        ],
        outputs=[{"name": "MODEL", "type": "MODEL", "links": []}],
        widgets=["minimax_h3_ref2va_pruned_int8_convrot.safetensors", "default"],
    )
    add_node(
        41, "Load LakonLab Adapter", [920, 710], [340, 106],
        title="pi-H3 2-step DWD Adapter",
        inputs=[
            {"name": "model", "type": "MODEL", "link": None},
            {"name": "adapter_name", "type": "COMBO", "widget": {"name": "adapter_name"}, "link": None},
            {"name": "adapter_strength", "type": "FLOAT", "widget": {"name": "adapter_strength"}, "link": None},
        ],
        outputs=[{"name": "MODEL", "type": "MODEL", "links": []}],
        widgets=["pi_h3_2step_dwd_adapter_int8_convrot.safetensors", 1.0],
    )
    add_node(
        42, "MiniMaxH3SigmaShift", [920, 890], [340, 82],
        title="MiniMax H3 Sigma Shift",
        inputs=[
            {"name": "model", "type": "MODEL", "link": None},
            {"name": "shift_video", "type": "FLOAT", "widget": {"name": "shift_video"}, "link": None},
            {"name": "shift_audio", "type": "FLOAT", "widget": {"name": "shift_audio"}, "link": None},
        ],
        outputs=[{"name": "MODEL", "type": "MODEL", "links": []}],
        widgets=[12, 3],
    )
    add_node(
        43, "MiniMaxLowVRAMAttention", [920, 1040], [340, 64],
        title="LowVRAM Attention",
        inputs=[
            {"name": "model", "type": "MODEL", "link": None},
            {"name": "head_chunks", "type": "INT", "widget": {"name": "head_chunks"}, "link": None},
        ],
        outputs=[{"name": "MODEL", "type": "MODEL", "links": []}],
        widgets=[4],
    )
    add_node(
        44, "MiniMaxChunkFeedForward", [920, 1170], [340, 82],
        title="Chunk FeedForward",
        inputs=[
            {"name": "model", "type": "MODEL", "link": None},
            {"name": "chunks", "type": "INT", "widget": {"name": "chunks"}, "link": None},
            {"name": "seq_threshold", "type": "INT", "widget": {"name": "seq_threshold"}, "link": None},
        ],
        outputs=[{"name": "MODEL", "type": "MODEL", "links": []}],
        widgets=[2, 4096],
    )
    add_node(
        45, "CLIPLoader", [1320, 560], [340, 106],
        title="Qwen3-VL 32B",
        inputs=[
            {"name": "clip_name", "type": "COMBO", "widget": {"name": "clip_name"}, "link": None},
            {"name": "type", "type": "COMBO", "widget": {"name": "type"}, "link": None},
            {"name": "device", "type": "COMBO", "shape": 7, "widget": {"name": "device"}, "link": None},
        ],
        outputs=[{"name": "CLIP", "type": "CLIP", "links": []}],
        widgets=["qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "minimax", "default"],
    )
    add_node(
        46, "VAELoader", [1320, 740], [340, 58],
        title="Video VAE",
        inputs=[{"name": "vae_name", "type": "COMBO", "widget": {"name": "vae_name"}, "link": None}],
        outputs=[{"name": "VAE", "type": "VAE", "links": []}],
        widgets=["minimax_h3_video_vae_int8_convrot.safetensors"],
    )
    add_node(
        47, "VAELoader", [1320, 870], [340, 58],
        title="Audio VAE",
        inputs=[{"name": "vae_name", "type": "COMBO", "widget": {"name": "vae_name"}, "link": None}],
        outputs=[{"name": "VAE", "type": "VAE", "links": []}],
        widgets=["minimax_h3_audio_vae_fp32.safetensors"],
    )
    add_node(
        48, "KSamplerSelect", [1320, 1000], [340, 58],
        title="Sampler (euler)",
        inputs=[{"name": "sampler_name", "type": "COMBO", "widget": {"name": "sampler_name"}, "link": None}],
        outputs=[{"name": "SAMPLER", "type": "SAMPLER", "links": []}],
        widgets=["euler"],
    )
    add_node(
        49, "pi-Flow Scheduler", [1320, 1130], [340, 130],
        title="pi-Flow Scheduler (2-step)",
        inputs=[
            {"name": "model", "type": "MODEL", "link": None},
            {"name": "steps", "type": "INT", "widget": {"name": "steps"}, "link": None},
            {"name": "min_raw_t", "type": "FLOAT", "widget": {"name": "min_raw_t"}, "link": None},
            {"name": "max_raw_t", "type": "FLOAT", "widget": {"name": "max_raw_t"}, "link": None},
            {"name": "final_step_size_scale", "type": "FLOAT", "widget": {"name": "final_step_size_scale"}, "link": None},
        ],
        outputs=[{"name": "SIGMAS", "type": "SIGMAS", "links": []}],
        widgets=[2, 0.0, 0.93, 0.6],
    )

    # Connect boundary inputs (-10)
    connect(-10, 0, 20, "image", "IMAGE")
    connect(-10, 1, 11, "seed", "INT")
    connect(-10, 1, 16, "seed", "INT")
    connect(-10, 1, 30, "seed", "INT")
    connect(-10, 1, 31, "seed", "INT")
    connect(-10, 2, 11, "lyrics", "STRING")
    connect(-10, 2, 16, "lyrics", "STRING")
    connect(-10, 3, 11, "style", "STRING")
    connect(-10, 3, 16, "style", "STRING")

    # Connect YuE2 & H3 model pipeline
    connect(10, 0, 11, "music_model", "YUE2_MODEL")
    connect(11, 1, 15, "score_abc", "STRING")
    connect(10, 0, 16, "music_model", "YUE2_MODEL")
    connect(15, 0, 16, "score_abc", "STRING")
    connect(10, 0, 12, "music_model", "YUE2_MODEL")
    connect(16, 0, 12, "composition", "YUE2_PLAN")
    connect(10, 1, 13, "audio_decoder", "YUE2_VAE")
    connect(12, 0, 13, "music_latents", "YUE2_LATENTS")
    connect(13, 0, 14, "audio", "AUDIO")
    connect(13, 0, 20, "audio", "AUDIO")

    connect(40, 0, 41, "model", "MODEL")
    connect(41, 0, 42, "model", "MODEL")
    connect(42, 0, 43, "model", "MODEL")
    connect(43, 0, 44, "model", "MODEL")
    connect(44, 0, 49, "model", "MODEL")

    # Step 4.5: Stage Conditioning Gate (batch all 12x TextEncode, then unload 15GB Text Encoder before H3)
    sg_gate_inputs = [{"name": f"cond_{i:02d}", "type": "CONDITIONING", "link": None} for i in range(1, 13)]
    sg_gate_inputs.extend([
        {"name": "unload_models", "type": "BOOLEAN", "widget": {"name": "unload_models"}, "link": None},
        {"name": "free_cache", "type": "BOOLEAN", "widget": {"name": "free_cache"}, "link": None},
        {"name": "label", "type": "STRING", "shape": 7, "widget": {"name": "label"}, "link": None},
    ])
    sg_gate_outputs = [{"name": f"cond_{i:02d}", "type": "CONDITIONING", "links": []} for i in range(1, 13)]
    add_node(
        50, "AnimeOP_StageConditioningGate", [1720, 760], [340, 380],
        title="Step 4.5: Batch 12x TextEncode & Unload TE",
        inputs=sg_gate_inputs,
        outputs=sg_gate_outputs,
        widgets=[True, True, "After 12x TextEncode -> Before H3"],
        color="#332", bgcolor="#553",
    )

    # 12 Sequential Scenes (TextEncode batched upfront -> H3 runs sequentially)
    gate_root_src = (20, 1)
    prev_gate_src = gate_root_src
    prev_clip_src = None
    clip_sources = []

    for i in range(1, 13):
        base = 100 + (i - 1) * 10
        row = (i - 1) // 4
        col = (i - 1) % 4
        ox = 200 + col * 920
        oy = 1380 + row * 520

        nid_cond = base + 0
        nid_noise = base + 1
        nid_guider = base + 2
        nid_sampler = base + 3
        nid_decode = base + 4
        nid_save = base + 5

        add_node(
            nid_cond, "MiniMaxH3ReferenceToVideo", [ox, oy], [260, 240],
            title=f"Scene {i:02d} Ref2VA",
            inputs=[
                {"name": "clip", "type": "CLIP", "link": None},
                {"name": "vae", "type": "VAE", "shape": 7, "link": None},
                {"name": "audio_vae", "type": "VAE", "shape": 7, "link": None},
                {"name": "prompt", "type": "STRING", "widget": {"name": "prompt"}, "link": None},
                {"name": "width", "type": "INT", "widget": {"name": "width"}, "link": None},
                {"name": "height", "type": "INT", "widget": {"name": "height"}, "link": None},
                {"name": "length", "type": "INT", "widget": {"name": "length"}, "link": None},
                {"name": "ref_image_size", "type": "COMBO", "widget": {"name": "ref_image_size"}, "link": None},
                {"name": "ref_images.ref_image_0", "type": "IMAGE", "shape": 7, "link": None},
            ],
            outputs=[
                {"name": "positive", "type": "CONDITIONING", "links": []},
                {"name": "LATENT", "type": "LATENT", "links": []},
            ],
            widgets=["", WIDTH, HEIGHT, LENGTH, "match"],
        )
        add_node(
            nid_noise, "RandomNoise", [ox, oy + 310], [260, 82],
            title=f"Scene {i:02d} Noise",
            inputs=[{"name": "noise_seed", "type": "INT", "widget": {"name": "noise_seed"}, "link": None}],
            outputs=[{"name": "NOISE", "type": "NOISE", "links": []}],
            widgets=[DEFAULT_SEED + i, "fixed"],
        )
        add_node(
            nid_guider, "BasicGuider", [ox + 300, oy], [220, 56],
            title=f"Scene {i:02d} Guider",
            inputs=[
                {"name": "model", "type": "MODEL", "link": None},
                {"name": "conditioning", "type": "CONDITIONING", "link": None},
            ],
            outputs=[{"name": "GUIDER", "type": "GUIDER", "links": []}],
        )
        add_node(
            nid_sampler, "SamplerCustomAdvanced", [ox + 300, oy + 110], [220, 160],
            title=f"Scene {i:02d} Sampler",
            inputs=[
                {"name": "noise", "type": "NOISE", "link": None},
                {"name": "guider", "type": "GUIDER", "link": None},
                {"name": "sampler", "type": "SAMPLER", "link": None},
                {"name": "sigmas", "type": "SIGMAS", "link": None},
                {"name": "latent_image", "type": "LATENT", "link": None},
            ],
            outputs=[
                {"name": "output", "type": "LATENT", "links": []},
                {"name": "denoised_output", "type": "LATENT", "links": []},
            ],
        )
        add_node(
            nid_decode, "DWD Decode", [ox + 300, oy + 330], [220, 52],
            title=f"Scene {i:02d} DWD Decode",
            inputs=[{"name": "samples", "type": "LATENT", "link": None}],
            outputs=[{"name": "IMAGE", "type": "IMAGE", "links": []}],
        )
        add_node(
            nid_save, "AnimeOP_SaveSceneClip", [ox + 560, oy + 110], [280, 210],
            title=f"Scene {i:02d} Save & Free RAM",
            inputs=[
                {"name": "images", "type": "IMAGE", "link": None},
                {"name": "gate_image", "type": "IMAGE", "link": None},
                {"name": "prev_clip_path", "type": "STRING", "shape": 7, "link": None},
                {"name": "scene_index", "type": "INT", "widget": {"name": "scene_index"}, "link": None},
                {"name": "fps", "type": "FLOAT", "widget": {"name": "fps"}, "link": None},
                {"name": "target_frames", "type": "INT", "widget": {"name": "target_frames"}, "link": None},
                {"name": "run_tag", "type": "STRING", "widget": {"name": "run_tag"}, "link": None},
            ],
            outputs=[
                {"name": "clip_path", "type": "STRING", "links": []},
                {"name": "next_gate_image", "type": "IMAGE", "links": []},
            ],
            widgets=[i, FPS, TARGET_FRAMES, "anime_op_1min"],
        )

        connect(45, 0, nid_cond, "clip", "CLIP")
        connect(46, 0, nid_cond, "vae", "VAE")
        connect(47, 0, nid_cond, "audio_vae", "VAE")
        connect(30, i, nid_cond, "prompt", "STRING")
        connect(gate_root_src[0], gate_root_src[1], nid_cond, "ref_images.ref_image_0", "IMAGE")
        connect(nid_cond, 0, 50, f"cond_{i:02d}", "CONDITIONING")

        connect(31, i - 1, nid_noise, "noise_seed", "INT")
        connect(44, 0, nid_guider, "model", "MODEL")
        connect(50, i - 1, nid_guider, "conditioning", "CONDITIONING")

        connect(nid_noise, 0, nid_sampler, "noise", "NOISE")
        connect(nid_guider, 0, nid_sampler, "guider", "GUIDER")
        connect(48, 0, nid_sampler, "sampler", "SAMPLER")
        connect(49, 0, nid_sampler, "sigmas", "SIGMAS")
        connect(nid_cond, 1, nid_sampler, "latent_image", "LATENT")

        connect(nid_sampler, 0, nid_decode, "samples", "LATENT")
        connect(nid_decode, 0, nid_save, "images", "IMAGE")
        connect(prev_gate_src[0], prev_gate_src[1], nid_save, "gate_image", "IMAGE")
        if prev_clip_src is not None:
            connect(prev_clip_src[0], prev_clip_src[1], nid_save, "prev_clip_path", "STRING")

        prev_clip_src = (nid_save, 0)
        prev_gate_src = (nid_save, 1)
        clip_sources.append((i, nid_save, 0))

    # Step 5: Join 12 Clips + Audio
    join_inputs = [
        {"name": "clip_01", "type": "STRING", "link": None},
        {"name": "audio", "type": "AUDIO", "link": None},
    ]
    for i in range(2, 13):
        join_inputs.append({"name": f"clip_{i:02d}", "type": "STRING", "shape": 7, "link": None})
    join_inputs.extend([
        {"name": "filename_prefix", "type": "STRING", "widget": {"name": "filename_prefix"}, "link": None},
        {"name": "fps", "type": "FLOAT", "widget": {"name": "fps"}, "link": None},
        {"name": "audio_fade_out_sec", "type": "FLOAT", "widget": {"name": "audio_fade_out_sec"}, "link": None},
        {"name": "sync_to_audio_duration", "type": "BOOLEAN", "widget": {"name": "sync_to_audio_duration"}, "link": None},
    ])
    add_node(
        300, "AnimeOP_JoinSceneClips", [2000, 210], [420, 440],
        title="Step 5: Join 12 Clips + Sync Audio",
        inputs=join_inputs,
        outputs=[
            {"name": "video", "type": "VIDEO", "links": []},
            {"name": "output_mp4_path", "type": "STRING", "links": []},
        ],
        widgets=["AnimeOP/anime_op_1min", FPS, 1.5, True],
        color="#232", bgcolor="#353",
    )

    connect(20, 0, 300, "audio", "AUDIO")
    for i, src_id, src_slot in clip_sources:
        connect(src_id, src_slot, 300, f"clip_{i:02d}", "STRING")

    # Connect subgraph outputs (-20)
    connect(300, 0, -20, 0, "VIDEO")
    connect(20, 0, -20, 1, "AUDIO")

    return {
        "id": SUBGRAPH_ID,
        "version": 1,
        "state": {
            "lastGroupId": 0,
            "lastNodeId": 300,
            "lastLinkId": link_id,
            "lastRerouteId": 0,
        },
        "revision": 0,
        "config": {},
        "name": "Anime OP 1-Min Engine",
        "inputNode": {"id": -10, "bounding": [-80, 220, 160, 130]},
        "outputNode": {"id": -20, "bounding": [2280, 220, 160, 100]},
        "inputs": sg_inputs,
        "outputs": sg_outputs,
        "widgets": [],
        "nodes": nodes,
        "groups": [],
        "links": links,
        "extra": {},
    }


def build_ui_workflow():
    """
    ComfyUI UIグラフ形式（ネイティブSubgraph版）。
    メイン画面は「左：ユーザー入力4つ」「中央：サブシステム1個」「右：動画＆音楽プレビュー」のみの
    超すっきり7ノード・6配線レイアウト！
    """
    subgraph = _build_engine_subgraph()

    nodes = [
        {
            "id": 1,
            "type": "LoadImage",
            "pos": [40, 100],
            "size": [400, 380],
            "flags": {},
            "order": 0,
            "mode": 0,
            "title": "1. Character Image / キャラ画像",
            "inputs": [
                {"name": "image", "type": "COMBO", "widget": {"name": "image"}, "link": None},
                {"name": "upload", "type": "IMAGEUPLOAD", "widget": {"name": "upload"}, "link": None},
            ],
            "outputs": [
                {"name": "IMAGE", "type": "IMAGE", "links": [1]},
                {"name": "MASK", "type": "MASK", "links": []},
            ],
            "properties": {"Node name for S&R": "LoadImage"},
            "widgets_values": [DEFAULT_IMAGE, "image"],
            "color": "#2a363b",
            "bgcolor": "#3f5159",
        },
        {
            "id": 2,
            "type": "AnimeOP_GlobalSeed",
            "pos": [40, 560],
            "size": [400, 106],
            "flags": {},
            "order": 1,
            "mode": 0,
            "title": "2. Global Seed / 全体シード",
            "inputs": [
                {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
            ],
            "outputs": [
                {"name": "seed", "type": "INT", "links": [2]},
            ],
            "properties": {"Node name for S&R": "AnimeOP_GlobalSeed"},
            "widgets_values": [DEFAULT_SEED, "randomize"],
            "color": "#2a363b",
            "bgcolor": "#3f5159",
        },
        {
            "id": 3,
            "type": "PrimitiveStringMultiline",
            "pos": [40, 740],
            "size": [400, 230],
            "flags": {},
            "order": 2,
            "mode": 0,
            "title": "3. Lyrics / 歌詞",
            "inputs": [
                {"name": "value", "type": "STRING", "widget": {"name": "value"}, "link": None},
            ],
            "outputs": [
                {"name": "STRING", "type": "STRING", "links": [3]},
            ],
            "properties": {"Node name for S&R": "PrimitiveStringMultiline"},
            "widgets_values": [DEFAULT_LYRICS],
            "color": "#2a363b",
            "bgcolor": "#3f5159",
        },
        {
            "id": 4,
            "type": "PrimitiveStringMultiline",
            "pos": [40, 1040],
            "size": [400, 180],
            "flags": {},
            "order": 3,
            "mode": 0,
            "title": "4. Music Style / 楽曲スタイル",
            "inputs": [
                {"name": "value", "type": "STRING", "widget": {"name": "value"}, "link": None},
            ],
            "outputs": [
                {"name": "STRING", "type": "STRING", "links": [4]},
            ],
            "properties": {"Node name for S&R": "PrimitiveStringMultiline"},
            "widgets_values": [DEFAULT_STYLE],
            "color": "#2a363b",
            "bgcolor": "#3f5159",
        },
        {
            "id": 5,
            "type": SUBGRAPH_ID,
            "pos": [600, 440],
            "size": [400, 180],
            "flags": {},
            "order": 4,
            "mode": 0,
            "title": "Anime OP Engine / アニメOP生成",
            "inputs": [
                {"localized_name": "character_image", "name": "character_image", "type": "IMAGE", "link": 1},
                {"localized_name": "seed", "name": "seed", "type": "INT", "link": 2},
                {"localized_name": "lyrics", "name": "lyrics", "type": "STRING", "link": 3},
                {"localized_name": "music_style", "name": "music_style", "type": "STRING", "link": 4},
            ],
            "outputs": [
                {"label": "video", "localized_name": "video", "name": "video", "type": "VIDEO", "links": [5]},
                {"label": "music_audio", "localized_name": "audio", "name": "audio", "type": "AUDIO", "links": [6]},
            ],
            "properties": {"previewExposures": []},
            "widgets_values": [],
            "color": "#223",
            "bgcolor": "#335",
        },
        {
            "id": 6,
            "type": "SaveVideo",
            "pos": [1160, 100],
            "size": [600, 560],
            "flags": {},
            "order": 5,
            "mode": 0,
            "title": "5. Final Anime OP / 完成動画",
            "inputs": [
                {"localized_name": "video", "name": "video", "type": "VIDEO", "link": 5},
                {"localized_name": "filename_prefix", "name": "filename_prefix", "type": "STRING", "widget": {"name": "filename_prefix"}, "link": None},
                {"localized_name": "format", "name": "format", "type": "COMFY_DYNAMICCOMBO_V3", "widget": {"name": "format"}, "link": None},
                {"localized_name": "codec", "name": "codec", "type": "COMFY_DYNAMICCOMBO_V3", "widget": {"name": "codec"}, "link": None},
            ],
            "outputs": [],
            "properties": {"Node name for S&R": "SaveVideo"},
            "widgets_values": ["AnimeOP/anime_op_1min_final", "auto", "auto"],
            "color": "#232",
            "bgcolor": "#353",
        },
        {
            "id": 7,
            "type": "PreviewAudio",
            "pos": [1160, 740],
            "size": [600, 180],
            "flags": {},
            "order": 6,
            "mode": 0,
            "title": "6. Generated Music / 生成楽曲",
            "inputs": [
                {"localized_name": "audio", "name": "audio", "type": "AUDIO", "link": 6},
            ],
            "outputs": [],
            "properties": {"Node name for S&R": "PreviewAudio"},
            "widgets_values": [],
            "color": "#232",
            "bgcolor": "#353",
        },
    ]

    links = [
        [1, 1, 0, 5, 0, "IMAGE"],
        [2, 2, 0, 5, 1, "INT"],
        [3, 3, 0, 5, 2, "STRING"],
        [4, 4, 0, 5, 3, "STRING"],
        [5, 5, 0, 6, 0, "VIDEO"],
        [6, 5, 1, 7, 0, "AUDIO"],
    ]

    groups = [
        {"title": "1. Inputs / 入力", "bounding": [0, 0, 480, 1260], "color": "#3f789e"},
        {"title": "2. Engine / 処理エンジン", "bounding": [560, 340, 480, 340], "color": "#6a5acd"},
        {"title": "3. Outputs / 生成結果", "bounding": [1120, 0, 680, 960], "color": "#2a7e43"},
    ]

    return {
        "id": "f0e1d2c3-1b01-4a9e-9f01-aabbccddeeff",
        "revision": 0,
        "last_node_id": 7,
        "last_link_id": 6,
        "nodes": nodes,
        "links": links,
        "groups": groups,
        "definitions": {
            "subgraphs": [subgraph],
        },
        "config": {},
        "extra": {
            "ds": {"scale": 0.72, "offset": [40, 40]},
        },
        "version": 0.4,
    }


def main():
    root = Path(__file__).resolve().parent.parent
    wf_dir = root / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)

    ui_wf = build_ui_workflow()
    (wf_dir / "anime_op_1min_ref2va.json").write_text(
        json.dumps(ui_wf, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    api_full = build_api_workflow(include_yue2=True, run_tag="anime_op_1min_full", out_prefix="AnimeOP/anime_op_1min_full")
    (wf_dir / "anime_op_1min_ref2va.api.json").write_text(
        json.dumps(api_full, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    music_path = "op_music_60s.flac"
    api_video_only = build_api_workflow(
        include_yue2=False,
        audio_path=music_path,
        run_tag="anime_op_1min_video_only",
        out_prefix="AnimeOP/anime_op_1min_video_only",
    )
    (wf_dir / "02_video_only_12scenes.api.json").write_text(
        json.dumps(api_video_only, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print("Generated Subgraph UI workflow and API workflows successfully!")


if __name__ == "__main__":
    main()
