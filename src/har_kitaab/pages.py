"""Test pages and their answer key: rendering, the scan effect and the check page."""

import html
import json
import os
import random
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pypdfium2
from latex2mathml.converter import convert
from PIL import Image, ImageChops, ImageFilter

DPI = 200
CSS_DPI = 96
A4_CSS_PIXELS = (794, 1123)
SCAN_SEED = 2026
SCAN_TILT_DEGREES = 1.5
SCAN_BLUR_RADIUS = 0.8
SCAN_DARKEST_LIGHT = 200
SCAN_NOISE_RANGE = 24
SCAN_JPEG_QUALITY = 60


def load_key(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def fill_equations(template: str, rows: list[dict]) -> str:
    """Put each key equation in its {{number}} slot, so page and key cannot differ."""
    slots = [int(n) for n in re.findall(r"\{\{(\d+)\}\}", template)]
    numbers = [row["number"] for row in rows]
    if sorted(slots) != sorted(numbers):
        raise ValueError(f"page has slots {slots}, key has numbers {numbers}")
    mathml = {row["number"]: convert(row["latex"], display="block") for row in rows}
    return re.sub(r"\{\{(\d+)\}\}", lambda m: mathml[int(m[1])], template)


def render_pdf_page(
    pdf_path: Path, page_number: int, printed_number: int
) -> tuple[Image.Image, str]:
    """Return the picture and the PDF's own text; page_number counts from 1."""
    pdf = pypdfium2.PdfDocument(pdf_path)
    try:
        page = pdf[page_number - 1]
        text = page.get_textpage().get_text_bounded()
        if str(printed_number) not in text.split():
            raise ValueError(
                f"{pdf_path.name} page {page_number}: "
                f"printed number {printed_number} not found"
            )
        return page.render(scale=DPI / 72).to_pil().convert("RGB"), text
    finally:
        pdf.close()


def find_edge() -> str:
    candidates = [shutil.which("msedge")] + [
        str(Path(os.environ[name]) / "Microsoft/Edge/Application/msedge.exe")
        for name in ("ProgramFiles(x86)", "ProgramFiles")
        if name in os.environ
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    raise FileNotFoundError("Microsoft Edge was not found")


def screenshot_html(page_html: str, output: Path) -> None:
    """Take an A4 picture with Edge, in a throwaway profile."""
    width, height = A4_CSS_PIXELS
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        source = Path(folder) / "page.html"
        source.write_text(page_html, encoding="utf-8")
        subprocess.run(
            [
                find_edge(),
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--no-first-run",
                f"--user-data-dir={folder}/profile",
                f"--window-size={width},{height}",
                f"--force-device-scale-factor={DPI / CSS_DPI}",
                f"--screenshot={output.resolve()}",
                source.as_uri(),
            ],
            check=True,
            capture_output=True,
            timeout=60,
        )
    if not output.exists():
        raise RuntimeError(f"Edge did not save {output.name}")


def make_scan(clean: Image.Image, seed: int = SCAN_SEED) -> Image.Image:
    """Grey, tilted, slightly blurred, unevenly lit and noisy; same seed, same scan."""
    grey = clean.convert("L").rotate(
        SCAN_TILT_DEGREES, resample=Image.Resampling.BICUBIC, fillcolor=255
    )
    blurred = grey.filter(ImageFilter.GaussianBlur(SCAN_BLUR_RADIUS))
    light = (
        Image.linear_gradient("L")
        .rotate(90)
        .resize(blurred.size)
        .point(lambda v: SCAN_DARKEST_LIGHT + v * (255 - SCAN_DARKEST_LIGHT) // 255)
    )
    noise = Image.frombytes(
        "L", blurred.size, random.Random(seed).randbytes(blurred.width * blurred.height)
    ).point(lambda v: v * SCAN_NOISE_RANGE // 255)
    lit = ImageChops.multiply(blurred, light)
    return ImageChops.add(lit, noise, scale=1, offset=-SCAN_NOISE_RANGE // 2)


def save_scan(clean_path: Path, scan_path: Path) -> None:
    with Image.open(clean_path) as clean:
        make_scan(clean).save(scan_path, quality=SCAN_JPEG_QUALITY, dpi=(DPI, DPI))


def check_page_html(key: list[dict], pages_dir: Path, confirmed: bool) -> str:
    """Each clean page beside its key drawn as maths, for checking by eye."""
    sections = []
    for page in sorted({row["page"] for row in key}):
        name = f"{page}_clean.png"
        picture = (
            f'<img src="pages/{name}" alt="Test page {page}">'
            if (pages_dir / name).exists()
            else "<p><strong>Picture not added yet.</strong></p>"
        )
        rows = "".join(
            f"<li>{convert(row['latex'])}<br><code>{html.escape(row['latex'])}</code></li>"
            for row in key
            if row["page"] == page
        )
        sections.append(
            f"<section><h2>{page}</h2><div class='pair'>"
            f"<div>{picture}</div><ol>{rows}</ol></div></section>"
        )
    state = "Confirmed by a person and locked." if confirmed else "Not confirmed yet."
    return (
        '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
        "<title>Check the answer key</title><style>"
        'body{font-family:"Nirmala UI",sans-serif;margin:2rem;color:#111;background:#fff}'
        ".pair{display:grid;grid-template-columns:3fr 2fr;gap:2rem;align-items:start}"
        "img{width:100%;border:1px solid #777}li{margin-bottom:1rem}"
        "math{font-size:1.4rem}code{color:#444}</style></head><body>"
        "<h1>Check the answer key</h1><p><strong>" + state + "</strong> "
        "Compare each equation with the page. The key says what is printed, "
        "even where the book shows a student's mistake.</p>"
        + "\n".join(sections)
        + "</body></html>\n"
    )
