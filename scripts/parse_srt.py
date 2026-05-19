#!/usr/bin/env python3
"""SRT subtitle parser - converts SRT files to structured JSON."""

import argparse
import json
import re
import sys
from pathlib import Path


def parse_timestamp(ts: str) -> float:
    parts = ts.strip().replace(",", ".").split(":")
    if len(parts) == 3:
        h, m, s = parts
        return int(h) * 3600 + int(m) * 60 + float(s)
    elif len(parts) == 2:
        m, s = parts
        return int(m) * 60 + float(s)
    return float(ts)


def format_timestamp(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    ms = int((s - int(s)) * 1000)
    return f"{h:02d}:{m:02d}:{int(s):02d},{ms:03d}"


def parse_srt(content: str) -> list[dict]:
    blocks = re.split(r"\n\s*\n", content.strip())
    results = []

    for block in blocks:
        lines = block.strip().split("\n")
        if len(lines) < 3:
            continue

        try:
            index = int(lines[0].strip())
        except ValueError:
            continue

        time_match = re.match(
            r"(\d{1,2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d{1,2}:\d{2}:\d{2}[,.]\d{3})",
            lines[1].strip(),
        )
        if not time_match:
            continue

        start = parse_timestamp(time_match.group(1))
        end = parse_timestamp(time_match.group(2))
        text = " ".join(line.strip() for line in lines[2:])

        results.append(
            {
                "index": index,
                "text": text,
                "start": round(start, 3),
                "end": round(end, 3),
                "duration": round(end - start, 3),
            }
        )

    return results


def parse_plain_text(content: str, chars_per_sec: float = 4.0) -> list[dict]:
    sentences = re.split(r"[。！？；：…—.!?;\n]+", content.strip())
    sentences = [s.strip() for s in sentences if s.strip()]

    results = []
    current_time = 0.0

    for i, text in enumerate(sentences, 1):
        char_count = len(text)
        duration = max(char_count / chars_per_sec, 1.5)
        results.append(
            {
                "index": i,
                "text": text,
                "start": round(current_time, 3),
                "end": round(current_time + duration, 3),
                "duration": round(duration, 3),
            }
        )
        current_time += duration

    return results


def auto_parse(file_path: str) -> list[dict]:
    content = Path(file_path).read_text(encoding="utf-8")

    if re.search(r"\d{1,2}:\d{2}:\d{2}[,.]\d{3}\s*-->", content):
        return parse_srt(content)
    else:
        return parse_plain_text(content)


def main():
    parser = argparse.ArgumentParser(description="Parse SRT or plain text to structured JSON")
    parser.add_argument("--input", required=True, help="Input SRT or text file path")
    parser.add_argument("--output", required=True, help="Output JSON file path")
    parser.add_argument(
        "--chars-per-sec",
        type=float,
        default=4.0,
        help="Characters per second for plain text duration estimation (default: 4.0)",
    )
    args = parser.parse_args()

    if not Path(args.input).exists():
        print(f"Error: Input file not found: {args.input}", file=sys.stderr)
        sys.exit(1)

    content = Path(args.input).read_text(encoding="utf-8")

    if re.search(r"\d{1,2}:\d{2}:\d{2}[,.]\d{3}\s*-->", content):
        results = parse_srt(content)
    else:
        results = parse_plain_text(content, args.chars_per_sec)

    if not results:
        print("Error: No valid content parsed from input", file=sys.stderr)
        sys.exit(1)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Parsed {len(results)} segments, saved to {args.output}")
    total_duration = sum(s["duration"] for s in results)
    print(f"Total duration: {total_duration:.1f}s")


if __name__ == "__main__":
    main()
