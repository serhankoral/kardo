"""Generate a temporary, multi-resolution Windows ICO from a simple K glyph.

This source mirrors icon-dev.svg and uses only Python's standard library.
It is development-only artwork, not Kardo's approved release logo.
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path


SIZES = (16, 24, 32, 48, 64, 128, 256)
SUPERSAMPLE = 4
BACKGROUND = (164, 231, 205)
FOREGROUND = (19, 33, 31)
TILE_BOUNDS = (8.0, 8.0, 248.0, 248.0)
CORNER_RADIUS = 48.0
STROKE_RADIUS = 14.0
K_SEGMENTS = (
    ((84.0, 52.0), (84.0, 204.0)),
    ((96.0, 128.0), (184.0, 54.0)),
    ((96.0, 128.0), (184.0, 202.0)),
)


def in_rounded_tile(x: float, y: float) -> bool:
    left, top, right, bottom = TILE_BOUNDS
    if x < left or x >= right or y < top or y >= bottom:
        return False
    radius = CORNER_RADIUS
    center_x = left + radius if x < left + radius else right - radius
    center_y = top + radius if y < top + radius else bottom - radius
    if left + radius <= x < right - radius or top + radius <= y < bottom - radius:
        return True
    return (x - center_x) ** 2 + (y - center_y) ** 2 <= radius**2


def distance_to_segment_sq(x: float, y: float, start: tuple[float, float], end: tuple[float, float]) -> float:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    length_sq = dx * dx + dy * dy
    projection = ((x - start[0]) * dx + (y - start[1]) * dy) / length_sq
    projection = min(1.0, max(0.0, projection))
    nearest_x = start[0] + projection * dx
    nearest_y = start[1] + projection * dy
    return (x - nearest_x) ** 2 + (y - nearest_y) ** 2


def pixel_color(x: float, y: float) -> tuple[int, int, int, int]:
    if not in_rounded_tile(x, y):
        return (0, 0, 0, 0)
    if any(distance_to_segment_sq(x, y, a, b) <= STROKE_RADIUS**2 for a, b in K_SEGMENTS):
        return (*FOREGROUND, 255)
    return (*BACKGROUND, 255)


def render_rgba(size: int) -> bytes:
    output = bytearray()
    scale = 256.0 / size
    samples = range(SUPERSAMPLE)
    divisor = SUPERSAMPLE * SUPERSAMPLE
    for y in range(size):
        for x in range(size):
            red = green = blue = alpha = 0
            for sy in samples:
                for sx in samples:
                    point_x = (x + (sx + 0.5) / SUPERSAMPLE) * scale
                    point_y = (y + (sy + 0.5) / SUPERSAMPLE) * scale
                    pr, pg, pb, pa = pixel_color(point_x, point_y)
                    red += pr * pa
                    green += pg * pa
                    blue += pb * pa
                    alpha += pa
            out_alpha = round(alpha / divisor)
            if alpha:
                output.extend((
                    round(red / alpha),
                    round(green / alpha),
                    round(blue / alpha),
                    out_alpha,
                ))
            else:
                output.extend((0, 0, 0, 0))
    return bytes(output)


def png_chunk(kind: bytes, data: bytes) -> bytes:
    body = kind + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def encode_png(size: int, rgba: bytes) -> bytes:
    scanlines = b"".join(
        b"\x00" + rgba[row * size * 4 : (row + 1) * size * 4]
        for row in range(size)
    )
    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", header)
        + png_chunk(b"IDAT", zlib.compress(scanlines, level=9))
        + png_chunk(b"IEND", b"")
    )


def write_ico(path: Path, images: list[tuple[int, bytes]]) -> None:
    directory_size = 6 + 16 * len(images)
    offset = directory_size
    with path.open("wb") as icon:
        icon.write(struct.pack("<HHH", 0, 1, len(images)))
        for size, png in images:
            dimension = 0 if size == 256 else size
            icon.write(struct.pack(
                "<BBBBHHII",
                dimension, dimension, 0, 0, 1, 32, len(png), offset
            ))
            offset += len(png)
        for _, png in images:
            icon.write(png)


def verify_ico(path: Path, expected_sizes: tuple[int, ...]) -> None:
    data = path.read_bytes()
    reserved, icon_type, count = struct.unpack_from("<HHH", data, 0)
    if reserved != 0 or icon_type != 1 or count != len(expected_sizes):
        raise ValueError("ICO directory header is invalid")
    found_sizes: list[int] = []
    for index in range(count):
        entry_offset = 6 + index * 16
        width, height, _, _, planes, bits, byte_count, offset = struct.unpack_from(
            "<BBBBHHII", data, entry_offset
        )
        size = 256 if width == 0 and height == 0 else width
        if width != height and (width != 0 or height != 0):
            raise ValueError("ICO entry is not square")
        if planes != 1 or bits != 32:
            raise ValueError("ICO entry is not 32-bit RGBA")
        png = data[offset : offset + byte_count]
        if not png.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError(f"ICO {size}x{size} entry is not PNG encoded")
        png_width, png_height, depth, color_type = struct.unpack_from(">IIBB", png, 16)
        if (png_width, png_height, depth, color_type) != (size, size, 8, 6):
            raise ValueError(f"ICO {size}x{size} entry is not 8-bit RGBA")
        cursor = 8
        compressed = bytearray()
        while cursor < len(png):
            chunk_length = struct.unpack_from(">I", png, cursor)[0]
            chunk_start = cursor + 4
            chunk_type = png[chunk_start : chunk_start + 4]
            chunk_data = png[chunk_start + 4 : chunk_start + 4 + chunk_length]
            expected_crc = struct.unpack_from(">I", png, chunk_start + 4 + chunk_length)[0]
            if zlib.crc32(chunk_type + chunk_data) & 0xFFFFFFFF != expected_crc:
                raise ValueError(f"ICO {size}x{size} PNG chunk CRC is invalid")
            if chunk_type == b"IDAT":
                compressed.extend(chunk_data)
            cursor = chunk_start + 8 + chunk_length
            if chunk_type == b"IEND":
                break
        pixels = zlib.decompress(compressed)
        transparent = opaque = 0
        row_stride = 1 + size * 4
        if len(pixels) != row_stride * size:
            raise ValueError(f"ICO {size}x{size} PNG pixel data length is invalid")
        for row in range(size):
            row_start = row * row_stride
            if pixels[row_start] != 0:
                raise ValueError(f"ICO {size}x{size} PNG uses an unexpected filter")
            for column in range(size):
                alpha = pixels[row_start + 1 + column * 4 + 3]
                transparent += alpha == 0
                opaque += alpha == 255
        if transparent == 0 or opaque == 0:
            raise ValueError(f"ICO {size}x{size} entry does not preserve alpha transparency")
        found_sizes.append(size)
    if tuple(found_sizes) != expected_sizes:
        raise ValueError(f"Unexpected ICO size list: {found_sizes}")


def main() -> None:
    icon_dir = Path(__file__).resolve().parent
    images = [(size, encode_png(size, render_rgba(size))) for size in SIZES]
    ico_path = icon_dir / "icon.ico"
    write_ico(ico_path, images)
    verify_ico(ico_path, SIZES)
    preview = icon_dir.parents[3] / ".tools" / "kardo-dev-icon-preview.png"
    preview.parent.mkdir(parents=True, exist_ok=True)
    preview.write_bytes(next(png for size, png in images if size == 256))
    print(f"Generated temporary icon: {icon_dir / 'icon.ico'}")
    print(f"Sizes: {', '.join(str(size) for size in SIZES)}; RGBA/alpha transparency included")
    print(f"Preview: {preview}")


if __name__ == "__main__":
    main()
