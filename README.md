# Auto Video Generator

Input a topic or complete script, automatically generate a short video through AI image generation, TTS narration, HTML template rendering, and ffmpeg composition.

## Features

- **Topic-to-Video**: Input a topic, AI generates narration script and image prompts automatically
- **Script-to-Video**: Input an SRT or plain text file, skip the AI writing step
- **AI Image Generation**: Uses mmx CLI (MiniMax API) to generate images for each scene
- **AI TTS Narration**: Uses mmx CLI (MiniMax API) to synthesize speech for each sentence
- **HTML Template Rendering**: Chromium headless renders each sentence as a styled frame
- **8 Built-in Templates**: Mood, Business, Modern, Healing, Neon, Simple Black, Elegant, Book
- **Portrait & Landscape**: Supports 1080x1920 (portrait) and 1920x1080 (landscape)
- **BGM Mixing**: Optional background music with volume control via ffmpeg amix filter
- **Low Memory Optimized**: Designed for 2C2G servers with serial execution and immediate resource cleanup

## Prerequisites

- [mmx CLI](https://github.com/MiniMax-AI) installed and configured (`mmx --version`)
- [Playwright](https://playwright.dev/) Chromium installed (`python -m playwright install chromium`)
- [ffmpeg](https://ffmpeg.org/) installed (`ffmpeg -version`)
- Font files in `assets/fonts/` (SourceHanSerifSC, SourceHanSansSC, DINAlternate)

## Quick Start

### Generate video from a topic

```bash
python scripts/generate_video.py \
  --topic "如何增加被动收入" \
  --template template_1_mood \
  --orientation portrait \
  --output-dir ./output
```

### Generate video from a script file

```bash
python scripts/generate_video.py \
  --script examples/input.srt \
  --template template_2_business \
  --output-dir ./output
```

### With BGM

```bash
python scripts/generate_video.py \
  --topic "旅行的意义" \
  --template template_4_healing \
  --bgm assets/bgm/default.mp3 \
  --bgm-volume 0.4 \
  --output-dir ./output
```

## Usage

```
python scripts/generate_video.py [OPTIONS]

Required (one of):
  --topic TEXT          Video topic (AI will generate script)
  --script PATH         Script file path (SRT or plain text)

Optional:
  --template NAME       Template name (default: template_1_mood)
  --orientation ORIENT  portrait / landscape (default: portrait)
  --bgm PATH            BGM audio file path
  --bgm-volume FLOAT    BGM volume 0.0-1.0 (default: 0.4)
  --tts-volume FLOAT    Voice volume 0.0-1.0 (default: 1.0)
  --voice TEXT          TTS voice ID
  --language TEXT       TTS language code (default: zh)
  --title TEXT          Video title (auto-generated if empty)
  --author TEXT         Author name for template
  --brand TEXT          Brand name for template
  --output-dir PATH     Output directory (default: ./output)
  --skip-deps-check     Skip dependency verification
```

## Templates

| Template | Style | Description |
|----------|-------|-------------|
| `template_1_mood` | 情感文艺风 | Light gray gradient, centered serif text, image above |
| `template_2_business` | 商务专业风 | Dark blue gradient, full-screen image with overlay text |
| `template_3_modern` | 现代简约风 | Pure white with red accent, left-aligned sans text |
| `template_4_healing` | 治愈疗愈风 | Soft warm tones, gentle layout |
| `template_5_neon` | 赛博霓虹风 | Neon colors, futuristic style |
| `template_6_simple_black` | 极简黑白风 | Black and white, minimalist |
| `template_7_elegant` | 优雅知性风 | Elegant serif, refined layout |
| `template_8_book` | 书摘推荐风 | Book excerpt style, literary feel |

## Pipeline

```
Topic or Script
    ↓
[Step 1] Script Generation (LLM via mmx CLI)
    → sentences[] = [{text, image_prompt, duration}]
    ↓
[Step 2] Image Generation (mmx image generate × N, serial)
    → images[] = [{sentence_idx, image_path}]
    ↓
[Step 3] TTS Synthesis (mmx speech synthesize × N, serial)
    → audios[] = [{sentence_idx, audio_path, actual_duration}]
    ↓
[Step 4] Frame Rendering (Chromium headless × N, serial)
    → frames[] = [{sentence_idx, frame_path}]
    ↓
[Step 5] Video Composition (ffmpeg)
    → frame concat + audio merge + BGM mix
    → final_video.mp4
```

## Output Structure

```
output/
├── final_video.mp4
├── sentences.json
├── images/frame_001.png ...
├── audio/segment_001.mp3 ...
└── frames/frame_001.png ...
```

## Project Structure

```
auto-video-generator/
├── SKILL.md                    # Skill definition and execution steps
├── scripts/
│   ├── generate_video.py       # Main entry: orchestrates the full pipeline
│   ├── render_frame.py         # Single frame renderer (Chromium headless)
│   ├── parse_srt.py            # SRT / plain text parser
│   ├── compose_video.py        # ffmpeg video composition
│   └── utils.py                # Shared utilities
├── templates/
│   ├── template_1_mood/
│   ├── template_2_business/
│   ├── template_3_modern/
│   ├── template_4_healing/
│   ├── template_5_neon/
│   ├── template_6_simple_black/
│   ├── template_7_elegant/
│   └── template_8_book/
├── assets/
│   ├── fonts/                  # Font files (.gitkeep)
│   └── bgm/                    # Background music (.gitkeep)
├── references/
│   ├── mmx-cli-guide.md        # mmx CLI usage guide
│   └── template-spec.md        # Template development spec
└── examples/
    └── input.srt               # Sample SRT file
```

## Memory Constraints (2C2G)

This tool is designed to run on low-memory servers (2 cores, 2GB RAM):

| Rule | Reason |
|------|--------|
| Chromium: one instance, close after each render | ~300-400MB per instance |
| mmx CLI: serial calls only | ~20-30MB per call |
| ffmpeg: serial, not concurrent with Chromium | ~50-80MB |
| No long-running processes | Free memory after each step |
| Memory check at startup | Warn if available < 512MB |

## License

[MIT](LICENSE)
