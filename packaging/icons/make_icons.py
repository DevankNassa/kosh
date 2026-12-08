"""Draw the Kosh app icon (the "K" brand mark) and write kosh.png/.ico/.icns.

Run once after changing the design: `pip install pillow && python make_icons.py`.
The K is drawn as shapes, so no font is needed."""

from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ACCENT = (31, 58, 95, 255)  # --accent in frontend/src/styles.css
INK = (255, 255, 255, 255)


def draw(size: int = 1024) -> Image.Image:
    s = 4 * size  # draw large, scale down for smooth edges
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = round(s * 0.06)
    d.rounded_rectangle((pad, pad, s - pad, s - pad), radius=round(s * 0.22), fill=ACCENT)

    def u(x: float, y: float) -> tuple[int, int]:  # 0..1 units inside the tile
        return round(s * x), round(s * y)

    stem = 0.115
    left, top, bottom = 0.33, 0.27, 0.73
    d.rectangle((*u(left, top), *u(left + stem, bottom)), fill=INK)
    mid_y = 0.535
    # upper arm: from the stem's middle up to the top right
    d.polygon([u(left + stem, mid_y - 0.075), u(0.6, top), u(0.735, top), u(left + stem, mid_y + 0.07)], fill=INK)
    # lower leg: from the arm junction down to the bottom right
    d.polygon([u(0.475, 0.45), u(0.745, bottom), u(0.61, bottom), u(0.405, 0.535)], fill=INK)
    return img.resize((size, size), Image.LANCZOS)


def main() -> None:
    big = draw(1024)
    big.resize((512, 512), Image.LANCZOS).save(HERE / "kosh.png")
    big.save(HERE / "kosh.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    big.save(HERE / "kosh.icns")


if __name__ == "__main__":
    main()
