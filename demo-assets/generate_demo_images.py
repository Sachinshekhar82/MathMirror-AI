"""Generate synthetic handwritten-style notebook PNGs for MathMirror AI demos."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = ROOT / "demo-assets"
PUBLIC_DEMO_DIR = ROOT / "frontend" / "public" / "demo-assets"


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/segoesc.ttf",   # Segoe Script (handwritten feel)
        "C:/Windows/Fonts/comic.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _create_notebook_image(
    filename: str,
    question_line: str,
    attempt_lines: list[str],
) -> None:
    width, height = 960, 620
    img = Image.new("RGB", (width, height), (252, 251, 247))
    draw = ImageDraw.Draw(img)

    # Notebook horizontal ruled lines
    for y in range(85, height, 48):
        draw.line([(0, y), (width, y)], fill=(214, 226, 245), width=2)

    # Vertical red margin line
    draw.line([(96, 0), (96, height)], fill=(239, 154, 154), width=3)

    label_font = _load_font(18)
    title_font = _load_font(30)
    hand_font = _load_font(32)

    # Explicit synthetic label
    draw.rectangle([(120, 18), (545, 52)], fill=(238, 242, 255), outline=(99, 102, 241), width=2)
    draw.text((132, 24), "SYNTHETIC DEMO INPUT (CLASS 10)", fill=(49, 46, 129), font=label_font)

    # Question
    draw.text((120, 92), question_line, fill=(17, 24, 39), font=title_font)

    # Student handwritten attempt in blue ink
    ink = (29, 78, 216)
    y_cursor = 185
    for line in attempt_lines:
        draw.text((140, y_cursor), line, fill=ink, font=hand_font)
        y_cursor += 68

    for out_dir in (DEMO_DIR, PUBLIC_DEMO_DIR):
        out_dir.mkdir(parents=True, exist_ok=True)
        img.save(out_dir / filename, format="PNG")


def main() -> None:
    _create_notebook_image(
        "scenario_quadratic_cancellation.png",
        "Q: Solve  x² - 5x + 6 = 0",
        [
            "x² - 5x = -6",
            "x(x - 5) = -6",
            "x - 5 = -6",
            "x = -1",
        ],
    )
    _create_notebook_image(
        "scenario_sign_error.png",
        "Q: Solve  2(x - 3) = 10",
        [
            "2x - 3 = 10",
            "2x = 13",
            "x = 13/2",
        ],
    )
    print("Generated synthetic demo assets in demo-assets/ and frontend/public/demo-assets/.")


if __name__ == "__main__":
    main()
