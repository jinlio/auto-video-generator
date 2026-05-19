#!/usr/bin/env python3
"""Auto Video Generator - main entry point orchestrating the full pipeline."""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
SKILL_DIR = SCRIPT_DIR.parent

sys.path.insert(0, str(SCRIPT_DIR))
from utils import get_audio_duration, run_with_retries

ORIENTATIONS = {
    "portrait": (1080, 1920),
    "landscape": (1920, 1080),
}

TEMPLATES = {
    "template_1_mood": "情感文艺风",
    "template_2_business": "商务专业风",
    "template_3_modern": "现代简约风",
    "template_4_healing": "治愈疗愈风",
    "template_5_neon": "赛博霓虹风",
    "template_6_simple_black": "极简黑白风",
    "template_7_elegant": "优雅知性风",
    "template_8_book": "书摘推荐风",
}


def check_memory():
    try:
        import psutil
        available = psutil.virtual_memory().available / (1024 * 1024)
        if available < 512:
            print(f"WARNING: Available memory is {available:.0f}MB (< 512MB). Risk of OOM.")
        else:
            print(f"Available memory: {available:.0f}MB")
    except ImportError:
        print("psutil not installed, skipping memory check")


def check_dependencies():
    missing = []

    try:
        subprocess.run(["mmx", "--version"], capture_output=True, check=True)
    except (FileNotFoundError, subprocess.CalledProcessError):
        missing.append("mmx CLI")

    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
    except (FileNotFoundError, subprocess.CalledProcessError):
        missing.append("ffmpeg")

    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser_path = p.chromium.executable_path
            if not Path(browser_path).exists():
                missing.append("Playwright Chromium")
    except Exception:
        missing.append("Playwright Chromium")

    if missing:
        print(f"Missing dependencies: {', '.join(missing)}")
        sys.exit(1)

    print("All dependencies verified.")


NARRATION_PROMPT = """你是一位专业短视频文案专家。为以下话题创作{n_scenes}个分镜旁白，供TTS生成解说音频。

话题：{topic}

要求：
- 字数：{min_words}~{max_words}字，不少于{min_words}字
- 风格：像和朋友聊天，通俗易懂、真诚、有启发性，拒绝模板化表达
- 情感：温和、热情，像有见地的朋友在分享
- 断句用中文标点（，？！……：""），结尾不加句号
- 可适当引用权威内容（非强制），须自然融入不可编造
- 每个分镜开场必须自然多样，同一词作为开场最多出现1次
- 遵循"共鸣→观点→阐释→启发"的叙事逻辑
- 禁止URL、emoji、数字编号、空话套话

严格输出JSON，不要其他内容：
{{"narrations": ["第一段旁白", "第二段旁白", ...]}}"""

IMAGE_PROMPT_TEMPLATE = """你是一位专业视觉创意设计师，为视频文案创作英文图像提示词，将抽象概念转化为具体视觉场景。

为以下{narrations_count}段旁白各创作一个英文图像提示词：

{narrations_json}

要求：
- 必须使用英文（供AI图像生成模型使用）
- 结构：场景 + 人物动作 + 情感 + 象征元素
- 长度：50-100个英文单词
- 用象征手法可视化抽象概念（路径=选择，锁链=束缚等）
- 图像应服务于文案，成为文案的视觉延伸
- 每张图像必须有创意和视觉冲击力

严格输出JSON：
{{"image_prompts": ["English prompt 1", "English prompt 2", ...]}}"""


def _extract_llm_json(raw_output: str) -> dict | list | None:
    try:
        data = json.loads(raw_output)
        if isinstance(data, dict):
            if "content" in data and isinstance(data["content"], list):
                for item in data["content"]:
                    if isinstance(item, dict) and item.get("type") == "text":
                        inner = _extract_llm_json(item["text"])
                        if inner is not None:
                            return inner
            if "narrations" in data or "image_prompts" in data:
                return data
        if isinstance(data, list):
            return data
    except (json.JSONDecodeError, KeyError, TypeError):
        pass
    json_start = raw_output.find("{")
    bracket_start = raw_output.find("[")
    if json_start >= 0 and (bracket_start < 0 or json_start < bracket_start):
        json_end = raw_output.rfind("}") + 1
        if json_end > json_start:
            try:
                return json.loads(raw_output[json_start:json_end])
            except json.JSONDecodeError:
                pass
    if bracket_start >= 0:
        bracket_end = raw_output.rfind("]") + 1
        if bracket_end > bracket_start:
            try:
                return json.loads(raw_output[bracket_start:bracket_end])
            except json.JSONDecodeError:
                pass
    return None


def _call_llm(prompt: str, timeout: int = 300) -> str | None:
    try:
        result = subprocess.run(
            [
                "mmx", "text", "chat",
                "--message", prompt,
                "--max-tokens", "8192",
                "--timeout", "240",
            ],
            capture_output=True, text=True, timeout=timeout,
        )
        if result.returncode != 0:
            print(f"  mmx returned code {result.returncode}: {result.stderr[:200] if result.stderr else ''}", file=sys.stderr)
        return result.stdout.strip() if result.stdout else None
    except Exception as e:
        print(f"  mmx text chat failed: {e}", file=sys.stderr)
        return None


def generate_title_from_topic(topic: str) -> str:
    prompt = (
        f'为以下话题生成一个简短有力的视频标题（不超过15个字），只输出标题文字，不要任何标点符号或额外说明：\n\n"{topic}"'
    )
    raw = _call_llm(prompt, timeout=30)
    if raw:
        title = raw.strip().strip('"\'').rstrip('。，！？,.!?')
        if title and len(title) <= 20:
            return title
    return topic[:15]


def generate_script_from_topic(topic: str, output_dir: Path) -> tuple[list[dict], str]:
    print(f"\n[Step 1] Generating script from topic: {topic}")

    title = generate_title_from_topic(topic)
    print(f"  Title: {title}")

    n_scenes = 5
    narration_prompt = NARRATION_PROMPT.format(
        topic=topic, n_scenes=n_scenes, min_words=10, max_words=25
    )

    narrations = None
    raw = _call_llm(narration_prompt)
    if raw:
        parsed = _extract_llm_json(raw)
        if isinstance(parsed, dict) and "narrations" in parsed:
            narrations = parsed["narrations"]
        elif isinstance(parsed, list):
            narrations = parsed

    if not narrations:
        print("  Narration generation failed, using placeholder.")
        narrations = [
            f"关于{topic}，你真的了解吗",
            "很多人觉得这很简单，其实不然",
            "关键在于找到正确的方法",
            "一旦掌握了核心，一切都会不同",
            "从今天开始，做出改变吧",
        ]

    narrations_json = json.dumps({"narrations": narrations}, ensure_ascii=False, indent=2)
    image_prompt_text = IMAGE_PROMPT_TEMPLATE.format(
        narrations_count=len(narrations),
        narrations_json=narrations_json,
    )

    image_prompts = None
    raw2 = _call_llm(image_prompt_text)
    if raw2:
        parsed2 = _extract_llm_json(raw2)
        if isinstance(parsed2, dict) and "image_prompts" in parsed2:
            image_prompts = parsed2["image_prompts"]
        elif isinstance(parsed2, list):
            image_prompts = parsed2

    sentences = []
    for i, text in enumerate(narrations):
        img_p = image_prompts[i] if image_prompts and i < len(image_prompts) and isinstance(image_prompts[i], str) else "Cinematic scene, professional quality, 4k, detailed composition"
        sentences.append({
            "index": i + 1,
            "text": str(text),
            "image_prompt": str(img_p),
            "duration": 3.0,
        })

    sentences_path = output_dir / "sentences.json"
    sentences_path.write_text(json.dumps(sentences, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Script saved to {sentences_path} ({len(sentences)} segments)")
    return sentences, title


def load_script(script_path: str, output_dir: Path) -> tuple[list[dict], str]:
    print(f"\n[Step 1] Loading script from: {script_path}")

    from parse_srt import auto_parse

    sentences = auto_parse(script_path)
    title = Path(script_path).stem[:15]

    texts = [seg["text"] for seg in sentences]
    narrations_json = json.dumps({"narrations": texts}, ensure_ascii=False, indent=2)
    prompt = IMAGE_PROMPT_TEMPLATE.format(
        narrations_count=len(texts),
        narrations_json=narrations_json,
    )

    prompts = None
    raw = _call_llm(prompt)
    if raw:
        parsed = _extract_llm_json(raw)
        if isinstance(parsed, dict) and "image_prompts" in parsed:
            prompts = parsed["image_prompts"]
        elif isinstance(parsed, list):
            prompts = parsed

    for i, seg in enumerate(sentences):
        if prompts and i < len(prompts) and isinstance(prompts[i], str):
            seg["image_prompt"] = prompts[i]
        else:
            seg["image_prompt"] = "Cinematic scene, professional quality, 4k, detailed composition"

    sentences_path = output_dir / "sentences.json"
    sentences_path.write_text(json.dumps(sentences, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Script parsed: {len(sentences)} segments, saved to {sentences_path}")
    return sentences, title


def generate_images(sentences: list[dict], output_dir: Path) -> None:
    print(f"\n[Step 2] Generating {len(sentences)} images (serial)...")
    images_dir = output_dir / "images"
    images_dir.mkdir(exist_ok=True)

    for seg in sentences:
        idx = seg["index"]
        prompt = seg.get("image_prompt", "Cinematic scene, professional quality")
        output_path = images_dir / f"frame_{idx:03d}.png"

        print(f"  Generating image {idx}/{len(sentences)}: {prompt[:50]}...")
        output_path.unlink(missing_ok=True)
        cmd = [
            "mmx", "image", "generate",
            "--prompt", prompt,
            "--width", "1024",
            "--height", "1024",
            "--out", str(output_path),
        ]

        success = run_with_retries(cmd, timeout=120)

        if success and output_path.exists():
            seg["image_path"] = str(output_path)
        else:
            print(f"  ERROR: Failed to generate image for segment {idx}")
            seg["image_path"] = ""

    sentences_path = output_dir / "sentences.json"
    sentences_path.write_text(json.dumps(sentences, ensure_ascii=False, indent=2), encoding="utf-8")
    print("All images generated.")


def generate_tts(sentences: list[dict], output_dir: Path, voice: str = "", language: str = "zh") -> None:
    print(f"\n[Step 3] Generating TTS audio for {len(sentences)} segments (serial)...")
    audio_dir = output_dir / "audio"
    audio_dir.mkdir(exist_ok=True)

    for seg in sentences:
        idx = seg["index"]
        text = seg["text"]
        output_path = audio_dir / f"segment_{idx:03d}.mp3"

        print(f"  Generating TTS {idx}/{len(sentences)}: {text[:30]}...")
        output_path.unlink(missing_ok=True)
        cmd = [
            "mmx", "speech", "synthesize",
            "--text", text,
            "--language", language,
            "--out", str(output_path),
        ]
        if voice:
            cmd.extend(["--voice", voice])

        success = run_with_retries(cmd, timeout=120)

        if success and output_path.exists():
            actual_duration = get_audio_duration(str(output_path))
            if actual_duration > 0:
                seg["duration"] = round(actual_duration, 3)
                print(f"  Actual duration: {actual_duration:.2f}s")
            else:
                print(f"  Warning: Could not get audio duration, using estimated {seg['duration']}s")
            seg["audio_path"] = str(output_path)
        else:
            print(f"  ERROR: Failed to generate TTS for segment {idx}")
            seg["audio_path"] = ""

    sentences_path = output_dir / "sentences.json"
    sentences_path.write_text(json.dumps(sentences, ensure_ascii=False, indent=2), encoding="utf-8")
    print("All TTS audio generated.")


def render_frames(
    sentences: list[dict],
    output_dir: Path,
    template_name: str,
    orientation: str,
    title: str = "",
    author: str = "",
    brand: str = "",
) -> None:
    print(f"\n[Step 4] Rendering {len(sentences)} frames (serial, browser closes after each)...")
    frames_dir = output_dir / "frames"
    frames_dir.mkdir(exist_ok=True)

    template_path = SKILL_DIR / "templates" / template_name / "template.html"
    if not template_path.exists():
        print(f"Error: Template not found: {template_path}", file=sys.stderr)
        sys.exit(1)

    width, height = ORIENTATIONS[orientation]

    from render_frame import render_frame

    for seg in sentences:
        idx = seg["index"]
        output_path = frames_dir / f"frame_{idx:03d}.png"
        image_path = seg.get("image_path", "")

        print(f"  Rendering frame {idx}/{len(sentences)}...")
        render_frame(
            template_path=str(template_path),
            output_path=str(output_path),
            sentence=seg["text"],
            image_path=image_path,
            title=title,
            author=author,
            brand=brand,
            frame_index=idx,
            width=width,
            height=height,
        )
        print(f"  Frame {idx} rendered, browser closed.")

    print("All frames rendered.")


def compose_final_video(
    output_dir: Path,
    bgm_path: str = "",
    bgm_volume: float = 0.4,
    tts_volume: float = 1.0,
) -> str:
    print("\n[Step 5] Composing final video...")

    from compose_video import compose_video

    output_path = output_dir / "final_video.mp4"
    sentences_path = output_dir / "sentences.json"

    compose_video(
        frames_dir=str(output_dir / "frames"),
        audio_dir=str(output_dir / "audio"),
        sentences_path=str(sentences_path),
        output_path=str(output_path),
        bgm_path=bgm_path,
        bgm_volume=bgm_volume,
        tts_volume=tts_volume,
    )

    return str(output_path)


def main():
    parser = argparse.ArgumentParser(
        description="Auto Video Generator - generate short videos from topic or script"
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--topic", help="Video topic (AI will generate script)")
    group.add_argument("--script", help="Script file path (SRT or plain text)")
    parser.add_argument("--template", default="template_1_mood", choices=list(TEMPLATES.keys()))
    parser.add_argument("--orientation", default="portrait", choices=list(ORIENTATIONS.keys()))
    parser.add_argument("--bgm", default="", help="BGM audio file path")
    parser.add_argument("--bgm-volume", type=float, default=0.4)
    parser.add_argument("--tts-volume", type=float, default=1.0)
    parser.add_argument("--voice", default="", help="TTS voice ID")
    parser.add_argument("--language", default="zh", help="TTS language code (default: zh)")
    parser.add_argument("--title", default="", help="Video title (auto-generated if empty)")
    parser.add_argument("--author", default="", help="Author name for template")
    parser.add_argument("--brand", default="", help="Brand name for template")
    parser.add_argument("--output-dir", default="./output")
    parser.add_argument("--skip-deps-check", action="store_true")

    args = parser.parse_args()

    print("=" * 60)
    print("Auto Video Generator")
    print("=" * 60)

    check_memory()

    if not args.skip_deps_check:
        check_dependencies()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    start_time = time.time()

    if args.topic:
        sentences, title = generate_script_from_topic(args.topic, output_dir)
    else:
        sentences, title = load_script(args.script, output_dir)

    generate_images(sentences, output_dir)
    generate_tts(sentences, output_dir, voice=args.voice, language=args.language)
    render_frames(sentences, output_dir, template_name=args.template, orientation=args.orientation, title=title, author=args.author, brand=args.brand)
    final_path = compose_final_video(output_dir, bgm_path=args.bgm, bgm_volume=args.bgm_volume, tts_volume=args.tts_volume)

    elapsed = time.time() - start_time
    file_size = Path(final_path).stat().st_size / (1024 * 1024)

    print("\n" + "=" * 60)
    print("[Step 6] Generation Complete!")
    print(f"  Output: {final_path}")
    print(f"  Duration: {sum(s['duration'] for s in sentences):.1f}s")
    print(f"  Frames: {len(sentences)}")
    print(f"  File size: {file_size:.1f} MB")
    print(f"  Time elapsed: {elapsed:.1f}s")
    print("=" * 60)


if __name__ == "__main__":
    main()