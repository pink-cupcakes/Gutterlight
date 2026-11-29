"""Check image decoding, geometry, alpha, and optional sprite gutters."""
from PIL import Image

from common import Rejected

Image.MAX_IMAGE_PIXELS = 16_777_216


def inspect(path, request, *, raw=False):
    with Image.open(path) as image:
        if image.format != request["format"] or getattr(image, "n_frames", 1) != 1:
            raise Rejected(f"Expected one {request['format']} frame: {path.name}")
        image.verify()
    with Image.open(path) as image:
        image.load()
        if (not raw or request["processing"] == "copy") and image.size != (request["width"], request["height"]):
            raise Rejected(f"Unexpected image dimensions: {image.size}")
        alpha = image.convert("RGBA").getchannel("A")
        minimum, maximum = alpha.getextrema()
        if request["transparency"] == "required" and (minimum != 0 or maximum == 0):
            raise Rejected("Expected fully transparent and visible pixels")
        if request["transparency"] == "opaque" and minimum != 255:
            raise Rejected("Expected an opaque image")
        if "grid" in request:
            columns, rows, padding = (request["grid"][key] for key in ("columns", "rows", "padding"))
            width, height = image.size
            cell_width, cell_height = width // columns, height // rows
            if width % columns or height % rows or min(cell_width, cell_height) <= 2 * padding:
                raise Rejected("Sprite dimensions do not fit the requested grid")
            for row in range(rows):
                for column in range(columns):
                    x, y = column * cell_width, row * cell_height
                    bounds = alpha.crop((x, y, x + cell_width, y + cell_height)).getbbox()
                    if not bounds:
                        raise Rejected(f"Empty sprite cell at {column}, {row}")
                    left, top, right, bottom = bounds
                    if min(left, top, cell_width - right, cell_height - bottom) < padding:
                        raise Rejected(f"Sprite crosses gutter at {column}, {row}")
        return {"format": image.format, "width": image.width, "height": image.height, "alpha_range": [minimum, maximum]}


def process(source, destination, request):
    if request["processing"] == "copy":
        destination.write_bytes(source.read_bytes())
        return
    with Image.open(source) as image:
        size = (request["width"], request["height"])
        mode = "RGB" if request["format"] == "JPEG" else "RGBA"
        filter_ = Image.Resampling.NEAREST if "grid" in request else Image.Resampling.LANCZOS
        image.convert(mode).resize(size, filter_).save(destination, format=request["format"])
