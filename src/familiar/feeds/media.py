"""Dimensions and paper roles shared by feed rendering and its diagnostics."""
from familiar.instance.gate import shared


DERIVED_PAPER = 'derived-paper'


def image_size(path):
    try:
        from PIL import Image
    except ImportError:
        return None

    if path:
        try:
            with Image.open(path) as image:
                size = image.size
                return size[::-1] if image.getexif().get(274) in (5, 6, 7, 8) else size
        except (OSError, ValueError, Image.DecompressionBombError):
            pass
    return None


def size_fields(instance, asset):
    if not asset:
        return {}
    size = shared(instance, ('feed-image-size', asset), lambda: image_size(instance.media_file(asset)))
    return dict(zip(('width', 'height'), size)) if size else {}
