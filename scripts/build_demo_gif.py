from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FRAME_DIR = ROOT / "assets" / "demo-frames"
OUTPUT = ROOT / "assets" / "robocare-demo.gif"


def main() -> None:
    paths = [FRAME_DIR / f"{index:02d}.png" for index in range(1, 6)]
    frames: list[Image.Image] = []
    for path in paths:
        with Image.open(path) as source:
            resized = source.convert("RGB").resize((960, 640), Image.Resampling.LANCZOS)
            frames.append(resized.quantize(colors=128, method=Image.Quantize.MEDIANCUT))
    frames[0].save(
        OUTPUT,
        save_all=True,
        append_images=frames[1:],
        duration=[1400, 1200, 1000, 1600, 2200],
        loop=0,
        optimize=True,
        disposal=2,
    )


if __name__ == "__main__":
    main()
