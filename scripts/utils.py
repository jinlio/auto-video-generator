#!/usr/bin/env python3
"""Shared utilities for auto-video-generator scripts."""

import json
import subprocess
import sys
import time
from pathlib import Path


def run_with_retries(cmd: list[str], max_retries: int = 3, retry_delay: float = 2.0, timeout: int = 120) -> bool:
    for attempt in range(max_retries):
        try:
            subprocess.run(cmd, check=True, timeout=timeout)
            return True
        except subprocess.CalledProcessError as e:
            print(f"  Retry {attempt + 1}/{max_retries}: Command failed: {e}")
            if attempt < max_retries - 1:
                time.sleep(retry_delay)
        except subprocess.TimeoutExpired:
            print(f"  Retry {attempt + 1}/{max_retries}: Command timed out")
            if attempt < max_retries - 1:
                time.sleep(retry_delay)
    return False


def get_audio_duration(audio_path: str) -> float:
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", audio_path],
            capture_output=True, text=True, check=True,
        )
        info = json.loads(result.stdout)
        return float(info["format"]["duration"])
    except Exception as e:
        print(f"  ffprobe failed ({e}), trying ffmpeg fallback...", file=sys.stderr)
    try:
        result = subprocess.run(
            ["ffmpeg", "-i", audio_path],
            capture_output=True, text=True,
        )
        for line in result.stderr.split("\n"):
            if "Duration:" in line:
                parts = line.split("Duration:")[1].split(",")[0].strip()
                h, m, s = parts.split(":")
                return int(h) * 3600 + int(m) * 60 + float(s)
    except Exception as e:
        print(f"  ffmpeg duration fallback also failed: {e}", file=sys.stderr)
    return 0.0


SKILL_DIR = Path(__file__).parent.parent
SCRIPT_DIR = Path(__file__).parent
