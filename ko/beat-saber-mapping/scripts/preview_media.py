"""Read local evidence before accepting its digest. This makes no aesthetic judgement."""
from struct import error as StructError
from xml.etree import ElementTree

if __package__:
    from . import stage_media
else:
    import stage_media


RASTER = {".png": "PNG", ".jpeg": "JPEG", ".jpg": "JPEG", ".webp": "WEBP"}
VIDEO = {".mp4", ".mov", ".webm"}
SUFFIXES = VIDEO | set(RASTER) | {".svg"}


def drawing(path):
    """Parse through the closing tag. Leave SVG styling and actual visibility to the reviewer."""
    svg = "{http://www.w3.org/2000/svg}"
    shapes = {"path", "line", "polygon", "polyline", "rect", "circle", "ellipse", "text", "use", "image"}
    try:
        root = ElementTree.parse(path).getroot()
    except (ElementTree.ParseError, LookupError, UnicodeError, ValueError):
        return False
    if root.tag not in {"svg", svg + "svg"}:
        return False
    pending = list(root)
    while pending:
        node = pending.pop()
        name = node.tag.removeprefix(svg)
        if name in shapes:
            return True
        if name not in {"defs", "symbol", "mask", "pattern", "clipPath", "marker", "metadata"}:
            pending.extend(node)
    return False


def decode(path):
    """Decode a small first frame, never an embedded album cover or a network URL."""
    exe = stage_media.binary("ffmpeg")
    if not exe:
        tools = "FFmpeg" if path.suffix.casefold() in VIDEO else "Pillow or FFmpeg"
        raise ValueError(f"Use {tools} to read {path.name}, or provide an SVG preview")
    try:
        report = stage_media.run([exe, "-v", "error", "-nostdin", "-xerror",
                                  "-protocol_whitelist", "file,pipe", "-i", str(path.resolve()),
                                  "-map", "0:V:0", "-frames:v", "1", "-vf", "scale=16:16",
                                  "-f", "framecrc", "pipe:1"], 60)
    except ValueError:
        return False
    return any(row.strip() and not row.lstrip().startswith("#") for row in report.splitlines())


def visual(path):
    """Check the provided format and read one actual raster/video frame or an SVG tree."""
    suffix = path.suffix.casefold()
    if suffix not in SUFFIXES:
        return False
    if suffix == ".svg":
        return drawing(path)
    with path.open("rb") as f:
        head = f.read(16)
    if suffix in VIDEO:
        if suffix == ".webm":
            if not head.startswith(b"\x1aE\xdf\xa3"):
                return False
        elif head[4:8] not in (b"ftyp", b"wide", b"moov", b"mdat", b"free", b"skip"):
            return False
        return decode(path)
    kind = RASTER[suffix]
    valid = {"PNG": head.startswith(b"\x89PNG\r\n\x1a\n"),
             "JPEG": head.startswith(b"\xff\xd8\xff"),
             "WEBP": head[:4] == b"RIFF" and head[8:12] == b"WEBP"}
    if not valid[kind]:
        return False
    try:
        from PIL import Image
    except ImportError:
        return decode(path)
    try:
        with Image.open(path, formats=[kind]) as first:
            first.verify()
        with Image.open(path, formats=[kind]) as frame:
            frame.load()
            return frame.width > 0 and frame.height > 0
    except KeyError:  # Pillow installed without this format
        return decode(path)
    except (OSError, ValueError, SyntaxError, EOFError, StructError, Image.DecompressionBombError):
        return False
