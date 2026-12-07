"""Police DejaVu (fournie avec matplotlib, donc présente sur Colab)."""
from PIL import ImageFont


def font(size, bold=False):
    from matplotlib import font_manager
    name = "DejaVu Sans:bold" if bold else "DejaVu Sans"
    return ImageFont.truetype(font_manager.findfont(name), size)
