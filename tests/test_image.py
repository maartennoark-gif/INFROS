import gzip
import hashlib
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zipfile
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from mkimage import DATA_START, ESP_START, FAT_SECTORS, RESERVED, SECTOR, SECTORS, build_image
from package import package


class ImageTest(unittest.TestCase):
    def test_partition_and_removable_boot_path(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            payload = b"MZ" + bytes(range(256)) * 5
            first, second = folder / "first.img", folder / "second.img"
            build_image(payload, first)
            build_image(payload, second)
            with first.open("rb") as source, second.open("rb") as other:
                self.assertEqual(self.digest(source), self.digest(other))
                for lba in (1, SECTORS - 1):
                    source.seek(lba * SECTOR)
                    header = bytearray(source.read(92))
                    self.assertEqual(header[:8], b"EFI PART")
                    saved, = struct.unpack_from("<I", header, 16)
                    struct.pack_into("<I", header, 16, 0)
                    self.assertEqual(zlib.crc32(header), saved)
                    current, alternate = struct.unpack_from("<QQ", header, 24)
                    self.assertEqual((current, alternate), (lba, SECTORS - lba))
                    entries, count, size, crc = struct.unpack_from("<QIII", header, 72)
                    source.seek(entries * SECTOR)
                    self.assertEqual(zlib.crc32(source.read(count * size)), crc)
                source.seek((ESP_START + RESERVED) * SECTOR)
                fat = source.read(FAT_SECTORS * SECTOR)
                self.assertEqual(fat, source.read(FAT_SECTORS * SECTOR))
                self.assertEqual(struct.unpack_from("<3I", fat, 5 * 4), (6, 7, 0x0fffffff))
                source.seek(DATA_START * SECTOR)
                root, efi, boot = [source.read(SECTOR) for _ in range(3)]
                self.assertEqual(root[32:43], b"EFI        ")
                self.assertEqual(efi[64:75], b"BOOT       ")
                self.assertEqual(boot[64:75], b"BOOTX64 EFI")
                self.assertEqual(source.read(len(payload)), payload)

    def test_regular_files_only(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            protected = folder / "protected"
            protected.write_bytes(b"unchanged")
            link = folder / "link.img"
            link.symlink_to(protected)
            with self.assertRaises(ValueError):
                build_image(b"MZ" + bytes(64), link)
            with self.assertRaises(ValueError):
                package(protected, protected, link)
            self.assertEqual(protected.read_bytes(), b"unchanged")

    def test_reproducible_package(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            image = folder / "input.img"
            application = folder / "BOOTX64.EFI"
            payload = b"test image" * 100
            image.write_bytes(payload)
            application.write_bytes(b"MZ" + bytes(64))
            first, second = folder / "a.zip", folder / "b.zip"
            package(image, application, first)
            package(image, application, second)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with zipfile.ZipFile(first) as archive:
                self.assertIsNone(archive.testzip())
                self.assertEqual(gzip.decompress(archive.read("inferos-usb.img.gz")), payload)
                self.assertEqual(archive.read("EFI/BOOT/BOOTX64.EFI"), application.read_bytes())
                for line in archive.read("SHA256SUMS").decode().splitlines():
                    digest, name = line.split()
                    data = payload if name == "inferos-usb.img" else archive.read(name)
                    self.assertEqual(hashlib.sha256(data).hexdigest(), digest)

    @staticmethod
    def digest(source):
        return hashlib.file_digest(source, "sha256").digest()
