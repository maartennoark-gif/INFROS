"""Pack the published TinyStories checkpoint as signed five-bit matrix rows."""

import argparse
import hashlib
from pathlib import Path
import struct
import urllib.request
import zlib

REVISION = "0bd21da7698eaf29a0d7de3992de8a46ef624add"
ASSETS = {
    "stories260K.bin": (1056540, "b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696"),
    "tok512.bin": (6227, "037cb335abb25d1fa9e8ecae30ed2a3a8ace9302862ebcdc05d51a6bbb10c312"),
}
DIM, HIDDEN, LAYERS, KV, VOCAB = 64, 172, 5, 32, 512
SECTIONS = (
    ("EMBED", VOCAB, DIM, True), ("ATT_GAIN", LAYERS, DIM, False),
    ("QUERY", LAYERS * DIM, DIM, True), ("KEY", LAYERS * KV, DIM, True),
    ("VALUE", LAYERS * KV, DIM, True), ("ATT_OUT", LAYERS * DIM, DIM, True),
    ("FFN_GAIN", LAYERS, DIM, False), ("GATE", LAYERS * HIDDEN, DIM, True),
    ("DOWN", LAYERS * DIM, HIDDEN, True), ("UP", LAYERS * HIDDEN, DIM, True),
    ("FINAL_GAIN", 1, DIM, False), ("COS", 512, 4, False), ("SIN", 512, 4, False),
)


def read_asset(directory, name):
    size, digest = ASSETS[name]
    target = directory / name
    if target.is_file():
        with target.open("rb") as source:
            data = source.read(size + 1)
    else:
        url = f"https://huggingface.co/karpathy/tinyllamas/resolve/{REVISION}/stories260K/{name}"
        with urllib.request.urlopen(url, timeout=30) as source:
            data = source.read(size + 1)
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"{name} differs from the pinned checkpoint")
    if not target.exists():
        target.write_bytes(data)
    return data


def pack(weights, vocabulary):
    if struct.unpack_from("<7i", weights) != (64, 172, 5, 8, 4, 512, 512):
        raise ValueError("unexpected checkpoint shape")
    position = 28
    data = bytearray()
    offsets = []
    for name, rows, width, quantized in SECTIONS:
        offsets.append((name, len(data)))
        if not quantized:
            span = rows * width * 4
            data.extend(weights[position:position + span])
            position += span
            continue
        row_struct = struct.Struct(f"<{width}f")
        for _ in range(rows):
            row = row_struct.unpack_from(weights, position)
            position += row_struct.size
            scale = struct.pack("<f", max(map(abs, row)) / 15)
            divisor, = struct.unpack("<f", scale)
            codes = [max(-15, min(15, round(value / divisor))) for value in row] if divisor else [0] * width
            bits = sum((value & 31) << (column * 5) for column, value in enumerate(codes))
            data.extend(scale + bits.to_bytes((width + 7) // 8 * 5, "little"))
    if position != len(weights):
        raise ValueError("unexpected weight count")
    offsets.append(("VOCAB", len(data)))
    position = 4
    for _ in range(VOCAB):
        score, length = struct.unpack_from("<fI", vocabulary, position)
        position += 8
        piece = vocabulary[position:position + length]
        if not 1 <= len(piece) == length <= 8:
            raise ValueError("unexpected tokenizer piece")
        data.extend(struct.pack("<fI8s", score, length, piece))
        position += length
    if position != len(vocabulary):
        raise ValueError("unexpected vocabulary length")
    return data, offsets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("build", type=Path)
    args = parser.parse_args()
    args.checkpoint.mkdir(parents=True, exist_ok=True)
    data, offsets = pack(*(read_asset(args.checkpoint, name) for name in ASSETS))
    args.build.mkdir(parents=True, exist_ok=True)
    (args.build / "stories-q5.bin").write_bytes(data)
    definitions = "".join(f"%define WEIGHT_{name} {offset}\n" for name, offset in offsets)
    definitions += f"%define MODEL_BYTES {len(data)}\n%define MODEL_CRC 0x{zlib.crc32(data):08x}\n"
    (args.build / "story_offsets.inc").write_text(definitions)
    print(f"Packed {len(data):,} bytes of TinyStories Q5 weights and vocabulary")


if __name__ == "__main__":
    main()
