#!/usr/bin/env python3
"""Video composer - assembles frames, audio, and BGM into final video using ffmpeg.

Uses per-segment composition: each segment (1 frame + 1 audio) is composed
into a short clip first, then all clips are concatenated. This guarantees
frame-audio alignment regardless of missing segments or duration mismatches.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPT_DIR))
from utils import get_audio_duration


def compose_segment_clip(
    frame_path: str,
    audio_path: str,
    duration: float,
    output_path: str,
) -> bool:
    if not Path(frame_path).exists():
        print(f"  Warning: Frame not found: {frame_path}", file=sys.stderr)
        return False

    has_audio = Path(audio_path).exists() if audio_path else False

    if has_audio:
        actual_duration = get_audio_duration(audio_path)
        if actual_duration > 0:
            duration = actual_duration

    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", frame_path,
    ]

    if has_audio:
        cmd += ["-i", audio_path]

    cmd += [
        "-c:v", "libx264", "-preset", "medium",
        "-pix_fmt", "yuv420p",
        "-t", f"{duration:.3f}",
    ]

    if has_audio:
        cmd += ["-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-an"]

    cmd += [
        "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
        "-shortest",
        output_path,
    ]

    try:
        subprocess.run(cmd, check=True, capture_output=True)
        return True
    except subprocess.CalledProcessError as e:
        stderr_text = e.stderr.decode() if e.stderr else ""
        print(f"  Error composing segment: {stderr_text[:300]}", file=sys.stderr)
        return False


def compose_video(
    frames_dir: str,
    audio_dir: str,
    sentences_path: str,
    output_path: str,
    bgm_path: str = "",
    bgm_volume: float = 0.4,
    tts_volume: float = 1.0,
):
    if not Path(sentences_path).exists():
        print(f"Error: Sentences file not found: {sentences_path}", file=sys.stderr)
        sys.exit(1)

    sentences = json.loads(Path(sentences_path).read_text(encoding="utf-8"))

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    work_dir = output.parent
    clips_dir = work_dir / "clips"
    clips_dir.mkdir(exist_ok=True)

    clip_list = []

    print(f"Composing {len(sentences)} segment clips...")
    for seg in sentences:
        idx = seg["index"]
        frame_path = Path(frames_dir) / f"frame_{idx:03d}.png"
        audio_path = Path(audio_dir) / f"segment_{idx:03d}.mp3"
        duration = seg.get("duration", 3.0)
        clip_path = clips_dir / f"clip_{idx:03d}.mp4"

        print(f"  Segment {idx}: duration={duration:.2f}s, audio={'yes' if audio_path.exists() else 'no'}")

        ok = compose_segment_clip(
            frame_path=str(frame_path),
            audio_path=str(audio_path),
            duration=duration,
            output_path=str(clip_path),
        )

        if ok and clip_path.exists():
            clip_list.append(clip_path)
        else:
            print(f"  Skipping segment {idx} due to composition failure")

    if not clip_list:
        print("Error: No valid clips composed", file=sys.stderr)
        sys.exit(1)

    concat_list_path = work_dir / "clip_concat_list.txt"
    lines = [f"file '{p.resolve()}'" for p in clip_list]
    concat_list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    if bgm_path and Path(bgm_path).exists():
        merged_no_bgm = work_dir / "merged_no_bgm.mp4"
        cmd = [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_list_path),
            "-c", "copy", str(merged_no_bgm),
        ]
        print("Concatenating clips...")
        subprocess.run(cmd, check=True)

        video_duration = get_audio_duration(str(merged_no_bgm))
        fade_start = max(video_duration - 3, 0)
        print(f"Mixing BGM (volume={bgm_volume}, fade out at {fade_start:.1f}s)...")
        cmd = [
            "ffmpeg", "-y",
            "-i", str(merged_no_bgm),
            "-i", bgm_path,
            "-filter_complex",
            f"[0:a]volume={tts_volume}[a0];[1:a]volume={bgm_volume},afade=t=out:st={fade_start:.2f}:d=2[a1];[a0][a1]amix=inputs=2:duration=first:dropout_transition=3[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-shortest", str(output),
        ]
        subprocess.run(cmd, check=True)
        merged_no_bgm.unlink(missing_ok=True)
    else:
        cmd = [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_list_path),
            "-c", "copy", str(output),
        ]
        print("Concatenating clips (no BGM)...")
        subprocess.run(cmd, check=True)

    concat_list_path.unlink(missing_ok=True)
    for clip in clips_dir.glob("*"):
        clip.unlink(missing_ok=True)
    import shutil
    shutil.rmtree(clips_dir, ignore_errors=True)

    file_size = output.stat().st_size / (1024 * 1024)
    print(f"\nFinal video: {output}")
    print(f"File size: {file_size:.1f} MB")


def main():
    parser = argparse.ArgumentParser(description="Compose video from frames, audio, and BGM")
    parser.add_argument("--frames-dir", required=True)
    parser.add_argument("--audio-dir", required=True)
    parser.add_argument("--sentences", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--bgm", default="")
    parser.add_argument("--bgm-volume", type=float, default=0.4)
    parser.add_argument("--tts-volume", type=float, default=1.0)
    args = parser.parse_args()

    compose_video(
        frames_dir=args.frames_dir,
        audio_dir=args.audio_dir,
        sentences_path=args.sentences,
        output_path=args.output,
        bgm_path=args.bgm,
        bgm_volume=args.bgm_volume,
        tts_volume=args.tts_volume,
    )


if __name__ == "__main__":
    main()
