"""
=============================================================
AudioCraft 最佳实践：Ballz + Roguelike 游戏音效生成指南
硬件：RTX 5070 Ti (16GB VRAM)
=============================================================

目录：
  1. 环境安装
  2. 音效分类与 Prompt 设计
  3. 批量生成脚本
  4. 后处理与导出
  5. 调参技巧
"""

# =============================================================
# 第一部分：环境安装（详见 README.md）
# =============================================================


import os
import json
import time
from pathlib import Path

import torch
import torchaudio
from audiocraft.models import AudioGen
from audiocraft.data.audio import audio_write


# =============================================================
# 第二部分：Ballz + Roguelike 游戏音效分类与 Prompt 设计
# =============================================================
#
# 好的 Prompt 是高质量音效的关键。以下是针对你游戏类型精心设计的 Prompt。
# 原则：
#   - 用英文描述（模型英文训练数据最多）
#   - 描述要具体：材质、力度、环境、情绪
#   - 避免抽象描述，用物理现象代替

SOUND_EFFECTS = {

    # ── 核心玩法：球体相关 ──────────────────────────────
    "ball": {
        "ball_launch": [
            "short punchy whoosh sound of a ball being launched with force",
            "quick air burst sound, ball shooting forward, arcade style",
            "snappy projectile launch, short and satisfying pop whoosh",
        ],
        "ball_bounce_wall": [
            "rubber ball bouncing off a hard wall, short impact thud",
            "elastic ball hitting concrete wall with a quick boing",
            "short bouncy impact sound, ball ricocheting off solid surface",
        ],
        "ball_bounce_floor": [
            "ball bouncing on stone floor, short dull thump",
            "rubber ball hitting ground, quick muted bounce",
        ],
        "ball_hit_brick": [
            "ball smashing into a brick block, short cracking impact",
            "hard ball hitting a wooden block, satisfying crack sound",
            "projectile hitting a solid block, short punchy destruction hit",
        ],
        "ball_hit_metal": [
            "ball hitting metal surface, sharp metallic ping",
            "metallic clang of a ball striking steel, short and bright",
        ],
        "ball_split": [
            "magical splitting sound, one object dividing into many, sparkle whoosh",
            "quick shimmering split effect, arcade power-up activation",
        ],
    },

    # ── 方块/砖块破坏 ──────────────────────────────────
    "block": {
        "block_crack": [
            "stone block cracking under pressure, short fracture sound",
            "ceramic tile cracking, brief sharp snap",
        ],
        "block_destroy_stone": [
            "stone block shattering into pieces, crumbling debris",
            "rock breaking apart with rubble falling, short destruction",
        ],
        "block_destroy_wood": [
            "wooden crate smashing apart, splintering wood",
            "wood plank breaking with a snap and splinter sounds",
        ],
        "block_destroy_metal": [
            "metal block breaking with a heavy metallic crash",
            "steel plate shattering, sharp metallic destruction sound",
        ],
        "block_destroy_glass": [
            "glass shattering into pieces, bright crystalline breaking sound",
            "crystal block breaking, high pitched glass shatter",
        ],
        "block_destroy_explosive": [
            "small explosion with debris, punchy blast, arcade style",
            "short explosive burst with fire crackle and debris",
        ],
    },

    # ── Roguelike 系统 ─────────────────────────────────
    "roguelike": {
        "level_start": [
            "dungeon door opening with a heavy stone grinding sound",
            "heavy gate opening slowly, stone scraping, mysterious atmosphere",
        ],
        "level_complete": [
            "triumphant short fanfare, victory chime, bright and rewarding",
            "level complete jingle, ascending notes, cheerful and satisfying",
        ],
        "room_enter": [
            "footsteps entering a dark room, echo in stone chamber",
            "door creaking open revealing a new room, brief atmospheric",
        ],
        "treasure_chest_open": [
            "wooden chest opening with a creak, coins jingling inside",
            "treasure chest lid opening, magical sparkle and coin sounds",
        ],
        "trap_activate": [
            "mechanical trap triggering, spring loaded snap with danger",
            "spike trap activating, sharp metallic spring release",
        ],
        "secret_discover": [
            "mysterious discovery sound, magical chime with wonder",
            "hidden passage revealed, stone sliding with mystical shimmer",
        ],
    },

    # ── 道具与能力 ─────────────────────────────────────
    "powerup": {
        "powerup_collect": [
            "bright power-up pickup sound, ascending sparkle chime",
            "collecting a glowing orb, magical absorption with shimmer",
        ],
        "powerup_multiball": [
            "magical multiplication effect, shimmering split into many",
            "power surge splitting sound, energetic burst with sparkles",
        ],
        "powerup_fireball": [
            "fire ignition whoosh, ball engulfed in flames briefly",
            "flame power activation, short fire burst with heat sizzle",
        ],
        "powerup_shield": [
            "energy shield activating, electronic hum barrier forming",
            "protective bubble forming around, soft energy field sound",
        ],
        "powerup_speed": [
            "speed boost activation, quick accelerating whoosh",
            "turbo charge sound, fast wind rush with energy",
        ],
        "heal": [
            "gentle healing chime, soft magical restoration sound",
            "health restore, warm glowing sound with gentle bells",
        ],
        "coin_pickup": [
            "single coin pickup, bright metallic ding, arcade style",
            "gold coin collected, short satisfying chime clink",
        ],
    },

    # ── UI 与系统音效 ──────────────────────────────────
    "ui": {
        "menu_select": [
            "short UI click sound, soft button press",
            "menu selection click, brief digital tap",
        ],
        "menu_confirm": [
            "UI confirmation sound, positive short chime",
            "menu confirm beep, bright and affirming",
        ],
        "menu_back": [
            "UI back button sound, soft descending tone",
            "menu cancel, brief low pitched click",
        ],
        "pause": [
            "game pause sound, time stopping with a low hum",
        ],
        "game_over": [
            "game over sound, descending tones, somber and final",
            "defeat sound, low dramatic descending notes, brief",
        ],
        "countdown_tick": [
            "single clock tick, sharp and precise metronome click",
        ],
    },

    # ── 环境音效 ─────────────────────────────────────
    "ambient": {
        "dungeon_ambient": [
            "dark dungeon ambience, distant water dripping, eerie wind",
            "underground cave atmosphere, echoing drips, mysterious low hum",
        ],
        "fire_ambient": [
            "fire level ambience, crackling flames, heat and embers",
            "volcanic environment, lava bubbling, distant fire roaring",
        ],
        "ice_ambient": [
            "frozen cave ambience, cold wind howling, ice cracking",
            "arctic environment, blizzard wind, crystalline ice sounds",
        ],
        "boss_ambient": [
            "ominous boss room ambience, deep rumbling, tension building",
            "dark threatening atmosphere, low drone, danger approaching",
        ],
    },

    # ── Boss 与敌人 ─────────────────────────────────
    "enemy": {
        "enemy_hit": [
            "enemy taking damage, short impact with pain grunt",
            "creature hit by projectile, fleshy impact thud",
        ],
        "enemy_death": [
            "enemy defeated, dissolving into particles with a poof",
            "monster death sound, short burst then silence",
        ],
        "boss_appear": [
            "boss entrance, heavy ground shaking footstep, dramatic",
            "powerful entity appearing, deep rumble with energy surge",
        ],
        "boss_attack": [
            "heavy boss attack, powerful slam with shockwave",
            "massive creature striking ground, earth shaking impact",
        ],
        "boss_death": [
            "epic boss defeat, explosion with triumphant energy release",
            "large creature collapsing, heavy fall with dust and debris",
        ],
    },
}


# =============================================================
# 第三部分：批量生成脚本
# =============================================================

class SFXGenerator:
    """Ballz + Roguelike 游戏音效批量生成器"""

    def __init__(
        self,
        output_dir: str = "./generated_sfx",
        model_name: str = "facebook/audiogen-medium",
        device: str = "cuda",
    ):
        self.output_dir = Path(output_dir)
        self.device = device

        print(f"加载模型: {model_name} ...")
        print(f"设备: {device} | GPU: {torch.cuda.get_device_name(0)}")
        print(f"显存: {torch.cuda.get_device_properties(0).total_memory / 1024**3:.1f} GB")

        self.model = AudioGen.get_pretrained(model_name)
        print("模型加载完成！\n")

    def _get_params(self, category: str) -> dict:
        """根据音效类别返回最佳生成参数"""

        # 短音效：UI、碰撞、拾取
        short_categories = {"ui", "powerup", "ball"}
        # 中等音效：破坏、敌人、roguelike 事件
        medium_categories = {"block", "enemy", "roguelike"}
        # 长音效：环境音
        long_categories = {"ambient"}

        if category in short_categories:
            return {
                "duration": 2,        # 短音效 2 秒足够
                "top_k": 250,         # 较高 top_k 保证多样性
                "top_p": 0.0,
                "temperature": 1.0,
                "cfg_coef": 3.5,     # 较高引导系数 = 更贴合描述
            }
        elif category in medium_categories:
            return {
                "duration": 4,
                "top_k": 250,
                "top_p": 0.0,
                "temperature": 1.0,
                "cfg_coef": 3.0,
            }
        elif category in long_categories:
            return {
                "duration": 10,       # 环境音需要更长
                "top_k": 200,
                "top_p": 0.0,
                "temperature": 0.9,   # 稍低温度，环境音要稳定
                "cfg_coef": 2.5,
            }
        else:
            return {
                "duration": 3,
                "top_k": 250,
                "top_p": 0.0,
                "temperature": 1.0,
                "cfg_coef": 3.0,
            }

    def generate_category(
        self,
        category: str,
        sounds: dict,
        variants_per_prompt: int = 1,
    ):
        """生成某一类别的所有音效"""

        category_dir = self.output_dir / category
        category_dir.mkdir(parents=True, exist_ok=True)

        params = self._get_params(category)
        self.model.set_generation_params(**params)

        print(f"{'='*60}")
        print(f"类别: {category} | 时长: {params['duration']}s | cfg: {params['cfg_coef']}")
        print(f"{'='*60}")

        for sound_name, prompts in sounds.items():
            sound_dir = category_dir / sound_name
            sound_dir.mkdir(parents=True, exist_ok=True)

            print(f"\n  生成: {sound_name} ({len(prompts)} 个 prompt)")

            for prompt_idx, prompt in enumerate(prompts):
                for variant in range(variants_per_prompt):
                    start = time.time()

                    wav = self.model.generate([prompt])

                    elapsed = time.time() - start
                    filename = f"{sound_name}_v{prompt_idx}_{variant}"
                    filepath = sound_dir / filename

                    audio_write(
                        str(filepath),
                        wav[0].cpu(),
                        self.model.sample_rate,
                        strategy="loudness",       # 响度归一化
                        loudness_compressor=True,   # 动态压缩
                    )

                    print(f"    [{elapsed:.1f}s] {filename}.wav")

    def generate_all(self, variants_per_prompt: int = 1):
        """生成所有音效"""

        total_sounds = sum(
            len(prompts) * variants_per_prompt
            for category in SOUND_EFFECTS.values()
            for prompts in category.values()
        )
        print(f"即将生成 {total_sounds} 个音效文件...\n")

        start_all = time.time()

        for category, sounds in SOUND_EFFECTS.items():
            self.generate_category(category, sounds, variants_per_prompt)

        elapsed_all = time.time() - start_all
        print(f"\n{'='*60}")
        print(f"全部完成！共 {total_sounds} 个文件，耗时 {elapsed_all/60:.1f} 分钟")
        print(f"输出目录: {self.output_dir.resolve()}")
        print(f"{'='*60}")

    def generate_single(self, category: str, sound_name: str, variants: int = 3):
        """单独生成某个音效（用于试听和调参）"""

        if category not in SOUND_EFFECTS:
            print(f"类别 '{category}' 不存在。可用: {list(SOUND_EFFECTS.keys())}")
            return
        if sound_name not in SOUND_EFFECTS[category]:
            print(f"音效 '{sound_name}' 不存在。可用: {list(SOUND_EFFECTS[category].keys())}")
            return

        sounds = {sound_name: SOUND_EFFECTS[category][sound_name]}
        self.generate_category(category, sounds, variants_per_prompt=variants)


# =============================================================
# 第四部分：后处理工具
# =============================================================

def post_process(input_dir: str, output_dir: str, target_sample_rate: int = 44100):
    """
    后处理：统一采样率、裁剪静音、归一化

    依赖：pip install pyloudnorm soundfile
    """
    import soundfile as sf
    import numpy as np

    input_path = Path(input_dir)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    for wav_file in input_path.rglob("*.wav"):
        data, sr = sf.read(str(wav_file))

        # 1. 重采样到目标采样率
        if sr != target_sample_rate:
            waveform = torch.from_numpy(data).float()
            if waveform.dim() == 1:
                waveform = waveform.unsqueeze(0)
            else:
                waveform = waveform.T
            resampled = torchaudio.functional.resample(waveform, sr, target_sample_rate)
            data = resampled.squeeze().numpy()
            sr = target_sample_rate

        # 2. 裁剪首尾静音（阈值 -40dB）
        threshold = 10 ** (-40 / 20)
        abs_data = np.abs(data) if data.ndim == 1 else np.abs(data).max(axis=1)
        non_silent = np.where(abs_data > threshold)[0]
        if len(non_silent) > 0:
            start = max(0, non_silent[0] - int(0.01 * sr))   # 保留 10ms 余量
            end = min(len(data), non_silent[-1] + int(0.05 * sr))  # 尾部 50ms 余量
            data = data[start:end]

        # 3. 峰值归一化到 -1dB
        peak = np.abs(data).max()
        if peak > 0:
            target_peak = 10 ** (-1 / 20)
            data = data * (target_peak / peak)

        # 4. 保存
        rel_path = wav_file.relative_to(input_path)
        out_file = output_path / rel_path
        out_file.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(out_file), data, sr)

    print(f"后处理完成！输出: {output_path.resolve()}")


# =============================================================
# 第五部分：导出为游戏引擎格式
# =============================================================

def export_for_game_engine(
    input_dir: str,
    output_dir: str,
    format: str = "ogg",
    quality: float = 0.6,
):
    """
    导出为游戏引擎友好格式

    format: "ogg" (推荐，体积小) 或 "wav" (无损)
    quality: OGG 质量 0.0-1.0
    """
    import subprocess

    input_path = Path(input_dir)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # 需要安装 ffmpeg: conda install ffmpeg 或 下载添加到 PATH
    for wav_file in input_path.rglob("*.wav"):
        rel_path = wav_file.relative_to(input_path)
        out_file = output_path / rel_path.with_suffix(f".{format}")
        out_file.parent.mkdir(parents=True, exist_ok=True)

        if format == "ogg":
            cmd = [
                "ffmpeg", "-y", "-i", str(wav_file),
                "-c:a", "libvorbis", "-q:a", str(quality),
                str(out_file),
            ]
        else:
            cmd = ["ffmpeg", "-y", "-i", str(wav_file), str(out_file)]

        subprocess.run(cmd, capture_output=True)

    print(f"导出完成！格式: {format} | 输出: {output_path.resolve()}")

    # 生成音效清单 JSON（方便游戏引擎加载）
    manifest = {}
    for file in output_path.rglob(f"*.{format}"):
        rel = file.relative_to(output_path)
        parts = rel.parts
        if len(parts) >= 3:
            category, sound_name = parts[0], parts[1]
            if category not in manifest:
                manifest[category] = {}
            if sound_name not in manifest[category]:
                manifest[category][sound_name] = []
            manifest[category][sound_name].append(str(rel))

    manifest_path = output_path / "sfx_manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print(f"音效清单: {manifest_path}")


# =============================================================
# 主入口
# =============================================================

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Ballz+Roguelike 游戏音效生成器")
    parser.add_argument("--mode", choices=["all", "single", "process", "export"],
                        default="all", help="运行模式")
    parser.add_argument("--output", default="./generated_sfx", help="输出目录")
    parser.add_argument("--model", default="facebook/audiogen-medium",
                        choices=["facebook/audiogen-medium"],
                        help="AudioGen 模型")
    parser.add_argument("--variants", type=int, default=1,
                        help="每个 prompt 生成几个变体")
    parser.add_argument("--category", type=str, help="单独生成的类别")
    parser.add_argument("--sound", type=str, help="单独生成的音效名")
    parser.add_argument("--format", default="ogg", choices=["ogg", "wav"],
                        help="导出格式")

    args = parser.parse_args()

    if args.mode == "all":
        # ── 生成全部音效 ──
        gen = SFXGenerator(output_dir=args.output, model_name=args.model)
        gen.generate_all(variants_per_prompt=args.variants)

    elif args.mode == "single":
        # ── 单独生成某个音效（试听用）──
        if not args.category or not args.sound:
            print("单独模式需要 --category 和 --sound 参数")
            print(f"可用类别: {list(SOUND_EFFECTS.keys())}")
            exit(1)
        gen = SFXGenerator(output_dir=args.output, model_name=args.model)
        gen.generate_single(args.category, args.sound, variants=args.variants)

    elif args.mode == "process":
        # ── 后处理 ──
        post_process(args.output, args.output + "_processed")

    elif args.mode == "export":
        # ── 导出为游戏格式 ──
        processed_dir = args.output + "_processed"
        if not Path(processed_dir).exists():
            processed_dir = args.output
        export_for_game_engine(processed_dir, args.output + "_final", format=args.format)
