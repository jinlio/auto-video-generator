---
name: "auto-video-generator"
description: "Use when generating short videos from a topic or script, creating AI images, TTS narration, and composing final video automatically"
---

# Auto Video Generator

## Overview

Input a topic or complete script, automatically generate a short video through AI image generation, TTS narration, HTML template rendering, and ffmpeg composition.

## Prerequisites

- mmx CLI installed (`mmx --version`)
- Playwright Chromium installed (`python -m playwright install chromium`)
- ffmpeg installed (`ffmpeg -version`)
- Font files in `assets/fonts/`

## Input Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| topic | No* | Video topic (mutually exclusive with script) |
| script | No* | SRT/text file path (mutually exclusive with topic) |
| template | No | Template name, default `template_1_mood` |
| orientation | No | `portrait` (1080x1920) / `landscape` (1920x1080), default `portrait` |
| bgm | No | BGM audio path, no BGM if empty |
| bgm_volume | No | BGM volume 0.0-1.0, default 0.4 |
| tts_volume | No | Voice volume 0.0-1.0, default 1.0 |
| output_dir | No | Output directory, default `./output` |

*One of topic or script is required.

## Execution Steps

### Step 1: Obtain Script

**Branch A: User provides topic**
1. Use LLM to generate video script from topic
2. Output JSON: `[{"sentence": "xxx", "image_prompt": "english prompt", "duration": 3}, ...]`
3. Each sentence 15-30 chars, total 30-90 seconds
4. Image prompts must be in English (AI image models work best in English)

**Branch B: User provides script**
1. Read the script file
2. If SRT format: run `python scripts/parse_srt.py --input <path> --output output/sentences.json`
3. If plain text: split by sentences, estimate duration (Chinese ~4 chars/sec, English ~3 words/sec)
4. Auto-generate English image prompts for each sentence using LLM

### Step 2: Generate Images (Serial)

For each sentence, serial execution (2C2G memory constraint):
1. Extract image prompt from Step 1 output
2. Run: `mmx image generate --prompt "<prompt>" --width 1024 --height 1024 --out output/images/frame_NNN.png`
3. Wait for completion before next call
4. Save to `output/images/`

### Step 3: Generate TTS Audio (Serial)

For each sentence, serial execution:
1. Run: `mmx speech synthesize --text "<sentence>" --voice "<voice_id>" --out output/audio/segment_NNN.mp3`
2. Wait for completion, get actual audio duration
3. Update sentence duration with actual TTS duration (TTS duration is the master clock)
4. Save to `output/audio/`

### Step 4: Render Frame Images (Serial)

For each sentence, serial rendering with immediate browser close:
1. Replace template variables: `{{sentence}}`, `{{image_path}}`, `{{author}}`, `{{brand}}`, `{{frame_index}}`, `{{font_path_serif}}`, `{{font_path_sans}}`, `{{font_path_din}}`
2. Run: `python scripts/render_frame.py --template <path> --sentence "<text>" --image <path> --width 1080 --height 1920 --output output/frames/frame_NNN.png`
3. **Browser closes immediately after each frame** to free ~300-400MB memory
4. Save to `output/frames/`

### Step 5: Compose Video

1. Run: `python scripts/compose_video.py --frames-dir output/frames --audio-dir output/audio --sentences output/sentences.json [--bgm path] [--bgm-volume 0.4] --output output/final_video.mp4`
2. ffmpeg concat: frames + durations → silent video
3. Concatenate audio segments → full narration track
4. Merge video + narration audio
5. If BGM: ffmpeg amix filter for mixing

### Step 6: Report Result

1. Report completion
2. Provide output file path
3. Report video duration, frame count, file size

## 2C2G Memory Constraints

| Rule | Reason |
|------|--------|
| Chromium: one instance, close immediately after render | ~300-400MB per instance |
| mmx CLI: serial calls only | ~20-30MB per call, avoid stacking |
| ffmpeg: serial, not concurrent with Chromium | ~50-80MB |
| No long-running processes | Free memory after each step |
| Memory check at startup | Warn if available < 512MB |
| Configure 1-2GB swap | OOM safety net |

## Output Structure

```
output/
├── final_video.mp4
├── sentences.json
├── images/frame_001.png ...
├── audio/segment_001.mp3 ... full_narration.mp3
└── frames/frame_001.png ...
```

## Common Mistakes

| Mistake | Fix |
|---------|-----|
| Running mmx CLI calls in parallel | Always serial - one at a time |
| Not closing Chromium after render | Call browser.close() immediately |
| Using Chinese for image prompts | AI image models need English prompts |
| Estimating duration instead of using TTS actual | TTS duration is the master clock |
| No swap on 2C2G server | Configure 1-2GB swap |
