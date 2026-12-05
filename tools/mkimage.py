"""Write a reproducible GPT/FAT32 USB image to a regular file."""

import argparse
from pathlib import Path
import struct
import tempfile
import uuid
import zlib

SECTOR = 512
SECTORS = 73728
ESP_START = 2048
ESP_END = SECTORS - 34
ESP_SECTORS = ESP_END - ESP_START + 1
RESERVED = 32
FAT_SECTORS = (ESP_SECTORS + 127) // 128
DATA_START = ESP_START + RESERVED + 2 * FAT_SECTORS
ESP_TYPE = uuid.UUID("c12a7328-f81f-11d2-ba4b-00a0c93ec93b")
DISK_ID = uuid.UUID("b8da89f3-f163-5a72-be79-be7d891f5af0")
ESP_ID = uuid.UUID("8c278da6-c3fc-5d4c-9a7a-f80224de1c18")


def write_at(output, lba, data):
    output.seek(lba * SECTOR)
    output.write(data)


def gpt_header(current, alternate, entries, checksum, disk_id):
    sector = bytearray(SECTOR)
    struct.pack_into("<8sIIIIQQQQ16sQIII", sector, 0, b"EFI PART", 0x10000, 92, 0, 0,
                     current, alternate, 34, ESP_END, disk_id.bytes_le, entries, 128, 128, checksum)
    struct.pack_into("<I", sector, 16, zlib.crc32(sector[:92]))
    return sector


def write_gpt(output, disk_id, esp_id):
    mbr = bytearray(SECTOR)
    struct.pack_into("<B3sB3sII", mbr, 446, 0, b"\0\2\0", 0xee, b"\xff" * 3, 1, SECTORS - 1)
    mbr[-2:] = b"\x55\xaa"
    entries = bytearray(128 * 128)
    struct.pack_into("<16s16sQQQ72s", entries, 0, ESP_TYPE.bytes_le, esp_id.bytes_le,
                     ESP_START, ESP_END, 0, "InferOS USB".encode("utf-16-le"))
    crc = zlib.crc32(entries)
    write_at(output, 0, mbr)
    write_at(output, 1, gpt_header(1, SECTORS - 1, 2, crc, disk_id))
    write_at(output, 2, entries)
    write_at(output, SECTORS - 33, entries)
    write_at(output, SECTORS - 1, gpt_header(SECTORS - 1, 1, SECTORS - 33, crc, disk_id))


def entry(name, attr, cluster, size=0):
    record = bytearray(32)
    record[:11] = name
    record[11] = attr
    struct.pack_into("<H", record, 20, cluster >> 16)
    struct.pack_into("<HI", record, 26, cluster & 0xffff, size)
    return bytes(record)


def write_fat(output, application):
    data_clusters = ESP_SECTORS - RESERVED - 2 * FAT_SECTORS
    clusters = (len(application) + SECTOR - 1) // SECTOR
    assert 65525 <= data_clusters and clusters + 3 <= data_clusters
    boot = bytearray(SECTOR)
    struct.pack_into("<3s8sHBHBHHBHHHIIIHHIHH", boot, 0, b"\xeb\x58\x90", b"INFEROS ",
                     SECTOR, 1, RESERVED, 2, 0, 0, 0xf8, 0, 63, 255, ESP_START,
                     ESP_SECTORS, FAT_SECTORS, 0, 0, 2, 1, 6)
    struct.pack_into("<BBBI11s8s", boot, 64, 0x80, 0, 0x29, 0x494e4645, b"INFEROS USB", b"FAT32   ")
    boot[-2:] = b"\x55\xaa"
    info = bytearray(SECTOR)
    struct.pack_into("<I", info, 0, 0x41615252)
    struct.pack_into("<III", info, 484, 0x61417272, data_clusters - clusters - 3, 5 + clusters)
    struct.pack_into("<I", info, 508, 0xaa550000)
    for sector in (0, 6):
        write_at(output, ESP_START + sector, boot)
        write_at(output, ESP_START + sector + 1, info)
    fat = bytearray(FAT_SECTORS * SECTOR)
    struct.pack_into("<5I", fat, 0, 0x0ffffff8, 0x0fffffff, *([0x0fffffff] * 3))
    for cluster in range(5, 5 + clusters):
        struct.pack_into("<I", fat, cluster * 4, cluster + 1 if cluster + 1 < 5 + clusters else 0x0fffffff)
    for copy in range(2):
        write_at(output, ESP_START + RESERVED + copy * FAT_SECTORS, fat)
    root = entry(b"INFEROS USB", 8, 0) + entry(b"EFI        ", 0x10, 3)
    efi = (entry(b".          ", 0x10, 3) + entry(b"..         ", 0x10, 0)
           + entry(b"BOOT       ", 0x10, 4))
    boot_dir = (entry(b".          ", 0x10, 4) + entry(b"..         ", 0x10, 3)
                + entry(b"BOOTX64 EFI", 0x21, 5, len(application)))
    for index, content in enumerate((root, efi, boot_dir, application)):
        write_at(output, DATA_START + index, content)


def build_image(application, target, disk_id=DISK_ID, esp_id=ESP_ID):
    if not 64 <= len(application) <= 1024 * 1024 or not application.startswith(b"MZ"):
        raise ValueError("invalid or oversized EFI executable")
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ValueError("output must be a regular file")
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.truncate(SECTORS * SECTOR)
            write_gpt(stream, disk_id, esp_id)
            write_fat(stream, application)
            stream.flush()
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("application", type=Path)
    parser.add_argument("image", type=Path)
    args = parser.parse_args()
    with args.application.open("rb") as source:
        payload = source.read(1024 * 1024 + 1)
    build_image(payload, args.image)


if __name__ == "__main__":
    main()
