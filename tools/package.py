"""Bundle the compressed USB image, its hashes, and the boot guide."""

import argparse
import gzip
import hashlib
from pathlib import Path
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
GUIDES = ((ROOT / "docs/USB-START.md", "USB-START.md"),
          (ROOT / "docs/TINYSTORIES-LICENSE.txt", "TINYSTORIES-LICENSE.txt"),
          (ROOT / "LICENSE", "LICENSE"))


def package(image, application, target):
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ValueError("package output must be a regular file")
    raw_hash = hashlib.sha256()
    with tempfile.TemporaryFile() as output:
        with image.open("rb") as source, gzip.GzipFile(
            filename="", mode="wb", fileobj=output, compresslevel=9, mtime=0
        ) as compressed:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                raw_hash.update(chunk)
                compressed.write(chunk)
        output.seek(0)
        compressed_image = output.read()
    files = [("inferos-usb.img.gz", compressed_image), ("EFI/BOOT/BOOTX64.EFI", application.read_bytes())]
    files.extend((name, path.read_bytes()) for path, name in GUIDES)
    checksums = [f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in files]
    checksums.append(f"{raw_hash.hexdigest()}  inferos-usb.img\n")
    files.append(("SHA256SUMS", "".join(checksums).encode("ascii")))
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            with zipfile.ZipFile(output, "w") as archive:
                for name, data in files:
                    member = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                    member.external_attr = 0o100644 << 16
                    archive.writestr(member, data)
            output.flush()
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("application", type=Path)
    parser.add_argument("package", type=Path)
    args = parser.parse_args()
    package(args.image, args.application, args.package)


if __name__ == "__main__":
    main()
