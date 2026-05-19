#!/usr/bin/env python3
"""Single frame renderer - renders HTML template to PNG using Playwright."""

import argparse
import html as html_module
import sys
import tempfile
from pathlib import Path


def replace_template_variables(template_html: str, variables: dict) -> str:
    text_vars = {"sentence", "author", "brand", "frame_index", "title"}
    for key, value in variables.items():
        str_val = str(value)
        if key in text_vars:
            str_val = html_module.escape(str_val)
        template_html = template_html.replace(f"{{{{{key}}}}}", str_val)
    return template_html


def render_frame(
    template_path: str,
    output_path: str,
    sentence: str = "",
    image_path: str = "",
    title: str = "",
    author: str = "",
    brand: str = "",
    frame_index: int = 1,
    width: int = 1080,
    height: int = 1920,
    fonts_dir: str = "",
) -> str:
    template_content = Path(template_path).read_text(encoding="utf-8")

    abs_image_path = ""
    if image_path:
        abs_image_path = f"file://{Path(image_path).resolve()}"

    if not fonts_dir:
        fonts_dir = str(Path(template_path).parent.parent.parent / "assets" / "fonts")

    fonts = Path(fonts_dir)
    system_font_dirs = [
        Path("/usr/share/fonts/google-noto-cjk"),
        Path("/usr/share/fonts/truetype/noto"),
        Path("/usr/share/fonts/noto-cjk"),
    ]

    def find_font(local_name: str, system_names: list[str]) -> str:
        local_path = fonts / local_name
        if local_path.exists():
            return f"file://{local_path.resolve()}"
        for sdir in system_font_dirs:
            if sdir.exists():
                for sn in system_names:
                    candidate = sdir / sn
                    if candidate.exists():
                        return f"file://{candidate.resolve()}"
        return ""

    font_path_serif = find_font("SourceHanSerifSC-Regular.otf", [
        "NotoSerifCJK-Regular.ttc",
    ])
    font_path_sans = find_font("SourceHanSansSC-Regular.otf", [
        "NotoSansCJK-Regular.ttc",
    ])
    font_path_din = find_font("DINAlternate-Bold.otf", [])

    variables = {
        "sentence": sentence,
        "image_path": abs_image_path,
        "title": title,
        "author": author,
        "brand": brand,
        "frame_index": str(frame_index),
        "width": str(width),
        "height": str(height),
        "font_path_serif": font_path_serif,
        "font_path_sans": font_path_sans,
        "font_path_din": font_path_din,
    }

    rendered_html = replace_template_variables(template_content, variables)

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".html", delete=False, encoding="utf-8"
    ) as f:
        f.write(rendered_html)
        temp_html = f.name

    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-gpu",
                    "--disable-dev-shm-usage",
                    "--disable-software-rasterizer",
                ],
            )
            page = browser.new_page(viewport={"width": width, "height": height})
            page.goto(f"file://{Path(temp_html).resolve()}")
            page.wait_for_load_state("networkidle")
            page.screenshot(path=output_path, full_page=False)
            browser.close()
    except ImportError:
        print(
            "Error: Playwright not installed. Run: pip install playwright && python -m playwright install chromium",
            file=sys.stderr,
        )
        sys.exit(1)
    except Exception as e:
        print(f"Error: Failed to render frame: {e}", file=sys.stderr)
        sys.exit(1)
    finally:
        Path(temp_html).unlink(missing_ok=True)

    return output_path


def main():
    parser = argparse.ArgumentParser(description="Render HTML template to PNG frame")
    parser.add_argument("--template", required=True, help="HTML template file path")
    parser.add_argument("--output", required=True, help="Output PNG file path")
    parser.add_argument("--sentence", default="", help="Sentence text to display")
    parser.add_argument("--image", default="", help="Image file path for background")
    parser.add_argument("--title", default="", help="Video title")
    parser.add_argument("--author", default="", help="Author name")
    parser.add_argument("--brand", default="", help="Brand name")
    parser.add_argument("--frame-index", type=int, default=1, help="Frame index number")
    parser.add_argument("--width", type=int, default=1080, help="Frame width (default: 1080)")
    parser.add_argument("--height", type=int, default=1920, help="Frame height (default: 1920)")
    parser.add_argument("--fonts-dir", default="", help="Fonts directory path")
    args = parser.parse_args()

    if not Path(args.template).exists():
        print(f"Error: Template not found: {args.template}", file=sys.stderr)
        sys.exit(1)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    result = render_frame(
        template_path=args.template,
        output_path=str(output_path),
        sentence=args.sentence,
        image_path=args.image,
        title=args.title,
        author=args.author,
        brand=args.brand,
        frame_index=args.frame_index,
        width=args.width,
        height=args.height,
        fonts_dir=args.fonts_dir,
    )

    print(f"Frame rendered: {result}")


if __name__ == "__main__":
    main()
