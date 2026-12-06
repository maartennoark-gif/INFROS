"""Boot the read-only InferOS USB beside a writable virtual SSD, then remove it."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from mkimage import DATA_START, ESP_SECTORS, ESP_START, SECTOR, build_image

EXPECTED = (
    "Once upon a time, there was a little girl named Lily. She loved to play",
    "animals were going to the park. They were",
)


def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def wait_for(predicate, process, label):
    end = time.monotonic() + 40
    while time.monotonic() < end:
        if result := predicate():
            return result
        if process.poll() is not None:
            raise RuntimeError(f"QEMU exited while waiting for {label}")
        time.sleep(0.05)
    raise RuntimeError(f"timed out waiting for {label}")


class Qmp:
    def __init__(self, path):
        self.socket = socket.socket(socket.AF_UNIX)
        self.socket.settimeout(8)
        self.socket.connect(str(path))
        self.stream = self.socket.makefile("rwb")
        json.loads(self.stream.readline())
        self.run("qmp_capabilities")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stream.close()
        self.socket.close()

    def run(self, command, **arguments):
        self.stream.write((json.dumps({"execute": command, "arguments": arguments}) + "\n").encode())
        self.stream.flush()
        while True:
            result = json.loads(self.stream.readline())
            if "return" in result:
                return result["return"]
            if "error" in result:
                raise RuntimeError(result["error"])

    def key(self, key):
        self.run("send-key", keys=[{"type": "qcode", "data": key}], **{"hold-time": 30})
        time.sleep(0.08)

    def tap_sequence(self, *keys):
        events = [{"type": "key", "data": {"down": down, "key": {"type": "qcode", "data": key}}}
                  for key in keys for down in (True, False)]
        self.run("input-send-event", events=events)


def firmware(variable, filename):
    configured = os.environ.get(variable)
    candidate = Path(configured) if configured else Path("/usr/share/OVMF") / filename
    return candidate.resolve(strict=True)


def original_disk(folder):
    obj = folder / "original.obj"
    efi = folder / "original.efi"
    nasm = shlex.split(os.environ.get("NASM", "nasm"))
    linker = shlex.split(os.environ.get("LD", "ld"))
    subprocess.run([*nasm, "-w+error", "-f", "win64", "-o", str(obj), "tests/original_boot.asm"], check=True)
    subprocess.run([*linker, "-mi386pep", "--subsystem", "10", "--no-insert-timestamp",
                    "--enable-reloc-section", "-e", "efi_main", "-s", "-o", str(efi), str(obj)], check=True)
    drive = folder / "internal-ssd.img"
    build_image(efi.read_bytes(), drive, uuid.UUID(int=11), uuid.UUID(int=12))
    with drive.open("r+b") as output:
        output.seek(128 * 512)
        output.write(b"InferOS test SSD sentinel" * 17)
    return drive


def run_guest(folder, image, ssd, cpu, drive_type="nvme", corrupt=False):
    folder.mkdir()
    variables = folder / "vars.fd"
    shutil.copyfile(firmware("OVMF_VARS", "OVMF_VARS_4M.fd"), variables)
    phases = ((image, "usb"),) if corrupt else ((image, "usb"), (None, "ssd"))
    for usb, phase in phases:
        serial = folder / f"{phase}.log"
        qmp_path = folder / f"{phase}.sock"
        code = firmware("OVMF_CODE", "OVMF_CODE_4M.fd")
        qemu = shlex.split(os.environ.get("QEMU", "qemu-system-x86_64"))
        disk = {"driver": "file", "filename": str(ssd), "node-name": "ssd-file"}
        qemu += ["-machine", "q35,accel=tcg", "-cpu", cpu, "-m", "256", "-display", "none",
                 "-nic", "none", "-monitor", "none", "-no-reboot",
                 "-drive", f"if=pflash,unit=0,format=raw,readonly=on,file={code}",
                 "-drive", f"if=pflash,unit=1,format=raw,file={variables}",
                 "-blockdev", json.dumps(disk),
                 "-blockdev", "driver=raw,file=ssd-file,node-name=ssd",
                 "-serial", f"file:{serial}", "-qmp", f"unix:{qmp_path},server=on,wait=off"]
        if drive_type == "nvme":
            qemu += ["-device", "nvme,drive=ssd,serial=original-ssd,bootindex=2"]
        else:
            qemu += ["-device", "ide-hd,drive=ssd,bus=ide.0,bootindex=2"]
        if usb:
            qemu += ["-drive", f"if=none,id=stick,format=raw,readonly=on,file={usb}",
                     "-device", "qemu-xhci", "-device", "usb-storage,drive=stick,removable=on,bootindex=1",
                     "-device", "usb-kbd"]
        before = sha(ssd)
        with subprocess.Popen(qemu, stderr=subprocess.PIPE) as guest:
            def transcript():
                return serial.read_text(errors="replace") if serial.exists() else ""
            try:
                if corrupt:
                    guest.wait(timeout=45)
                    assert "Embedded model checksum failed." in transcript()
                    assert "Prompt> " not in transcript() and "Shutting down." in transcript()
                elif usb:
                    wait_for(lambda: "Prompt> " in transcript(), guest, "InferOS boot menu")
                    assert "InferOS USB  |  Offline  |  TinyStories Q5" in transcript()
                    with Qmp(qmp_path) as controller:
                        controller.key("ret")
                        wait_for(lambda: transcript().count("Prompt> ") >= 2, guest, "first generation")
                        for key in ("o", "n", "c", "x", "backspace", "e", "ret"):
                            controller.key(key)
                        wait_for(lambda: transcript().count("Prompt> ") >= 3, guest, "second generation")
                        responses = [line.partition("Story > ")[2].strip() for line in transcript().splitlines()
                                     if "Story > " in line]
                        assert tuple(responses) == EXPECTED, responses
                        controller.tap_sequence("ret", "esc")
                        wait_for(lambda: "Generation cancelled.\n\nPrompt> " in transcript(),
                                 guest, "cancelled generation and a fresh prompt")
                        controller.key("ret")
                        wait_for(lambda: transcript().count("Prompt> ") >= 5, guest, "generation after cancellation")
                        assert f"Story >  {EXPECTED[0]}" in transcript().split("Generation cancelled.", 1)[1]
                        stats = controller.run("query-blockstats", **{"query-nodes": True})
                        internal = next(node for node in stats if node.get("node-name") == "ssd")
                        assert internal["stats"]["wr_operations"] == internal["stats"]["wr_bytes"] == 0
                        controller.key("esc")
                    guest.wait(timeout=12)
                    assert "Shutting down." in transcript()
                else:
                    guest.wait(timeout=45)
                    assert "ORIGINAL SSD BOOTED" in transcript()
                    assert "InferOS USB" not in transcript()
                assert guest.returncode == 0, guest.stderr.read().decode(errors="replace")
            except Exception:
                print(transcript(), file=sys.stderr)
                raise
            finally:
                if guest.poll() is None:
                    guest.terminate()
                    guest.wait(timeout=5)
        assert before == sha(ssd), f"writable {drive_type} SSD changed during {phase} boot"
    if corrupt:
        print("Corrupt model rejected and SSD hash preserved")
    else:
        print(f"{cpu}, {drive_type}: USB generation passed, zero SSD writes, SSD boots after removing USB")


def clone_usb(folder, template, repository):
    checkout = folder / "checkout"
    checkout.mkdir()
    subprocess.run(["git", "clone", "--quiet", "--no-local", repository, str(checkout)], check=True)
    assert (checkout / "EFI/BOOT/BOOTX64.EFI").is_file()
    assert not (checkout / "build").exists()
    drive = folder / "clone-usb.img"
    shutil.copyfile(template, drive)
    volume = f"{drive}@@{ESP_START * SECTOR}"
    # Format a fresh FAT32 partition, then populate it from the clone alone.
    subprocess.run(["mformat", "-i", volume, "-F", "-T", str(ESP_SECTORS), "::"], check=True)
    subprocess.run(["mcopy", "-s", "-i", volume, *map(str, sorted(checkout.iterdir())), "::/"], check=True)
    return drive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--clone-source", help="boot a fresh clone from the repository or Git bundle")
    args = parser.parse_args()
    image = args.image.resolve(strict=True)
    before = sha(image)
    with tempfile.TemporaryDirectory(prefix="inferos-usb-") as workdir:
        folder = Path(workdir)
        ssd = original_disk(folder)
        larger_usb = folder / "larger-usb.img"
        shutil.copyfile(image, larger_usb)
        with larger_usb.open("r+b") as output:
            output.truncate(256 * 1024 * 1024)
        larger_before = sha(larger_usb)
        run_guest(folder / "amd-nvme", larger_usb, ssd, "qemu64")
        assert sha(larger_usb) == larger_before
        print("The 36 MiB raw image also booted when written to a 256 MiB virtual USB drive")
        run_guest(folder / "intel-sata", image, ssd, "Nehalem", "sata")
        if args.clone_source:
            cloned = clone_usb(folder, image, args.clone_source)
            clone_hash = sha(cloned)
            run_guest(folder / "clone", cloned, ssd, "qemu64")
            assert sha(cloned) == clone_hash
            print("A fresh Git clone booted directly from the virtual FAT32 USB root")
        corrupted = folder / "corrupt-usb.img"
        shutil.copyfile(image, corrupted)
        model = args.model.read_bytes()
        with corrupted.open("r+b") as output:
            output.seek((DATA_START + 3) * SECTOR)
            efi = output.read(1024 * 1024)
            offset = efi.index(model) + len(model) - 1
            output.seek((DATA_START + 3) * SECTOR + offset)
            output.write(bytes([model[-1] ^ 1]))
        run_guest(folder / "corrupt", corrupted, ssd, "qemu64", corrupt=True)
    assert before == sha(image)


if __name__ == "__main__":
    main()
