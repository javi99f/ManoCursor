from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
SIZE = 512


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    draw.rounded_rectangle((18, 18, 494, 494), radius=108, fill="#09111f")
    draw.rounded_rectangle((42, 42, 470, 470), radius=86, outline="#2dd4bf", width=12)

    hand = "#eef4fb"
    shadow = "#111c2e"
    draw.rounded_rectangle((158, 258, 355, 422), radius=62, fill=shadow, outline=hand, width=18)
    draw.line((204, 306, 204, 182), fill=hand, width=42)
    draw.line((258, 296, 258, 112), fill=hand, width=42)
    draw.line((312, 308, 312, 174), fill=hand, width=42)
    draw.line((354, 331, 354, 230), fill=hand, width=38)
    for x, y in ((204, 182), (258, 112), (312, 174), (354, 230)):
        draw.ellipse((x - 21, y - 21, x + 21, y + 21), fill=hand)

    draw.line((164, 326, 112, 274, 102, 246), fill=hand, width=40, joint="curve")
    draw.ellipse((82, 222, 124, 264), fill=hand)
    draw.ellipse((226, 198, 290, 262), outline="#2dd4bf", width=14)
    draw.ellipse((244, 216, 272, 244), fill="#2dd4bf")

    image.save(ASSETS / "icon.png")
    image.save(
        ASSETS / "icon.ico",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )


if __name__ == "__main__":
    main()
