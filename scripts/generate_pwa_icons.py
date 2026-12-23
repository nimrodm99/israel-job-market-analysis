"""Generate PWA PNG icons (192 / 512 / apple-touch 180) with Pillow.

Run by .github/workflows/docs-assets.yml so binary assets are produced in CI
from this text source instead of being committed by hand.
"""

from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "docs" / "icons"


def draw_icon(size: int) -> Image.Image:
    scale = size / 512
    img = Image.new("RGB", (size, size), "#0b1120")
    d = ImageDraw.Draw(img)

    def box(x0, y0, x1, y1):
        return [x0 * scale, y0 * scale, x1 * scale, y1 * scale]

    # background panel
    d.rounded_rectangle(box(0, 0, 512, 512), radius=96 * scale, fill="#0f1e3d")
    # briefcase handle
    d.rounded_rectangle(
        box(196, 128, 316, 196), radius=20 * scale, outline="#7dd3fc", width=max(2, int(22 * scale))
    )
    # briefcase body
    d.rounded_rectangle(
        box(96, 176, 416, 392), radius=28 * scale, fill="#111827",
        outline="#38bdf8", width=max(2, int(14 * scale)),
    )
    d.rectangle(box(96, 262, 416, 278), fill="#38bdf8")
    d.rounded_rectangle(box(226, 248, 286, 292), radius=10 * scale, fill="#f8fafc")
    # rising bars
    for x, top, color in [
        (150, 330, "#2dd4bf"),
        (206, 314, "#60a5fa"),
        (262, 296, "#fbbf24"),
        (318, 278, "#f472b6"),
    ]:
        d.rounded_rectangle(box(x, top, x + 34, 368), radius=6 * scale, fill=color)
    return img


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    draw_icon(512).save(OUT / "icon-512.png")
    draw_icon(192).save(OUT / "icon-192.png")
    draw_icon(180).save(OUT / "apple-touch-icon.png")
    print(f"Wrote PWA icons to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
