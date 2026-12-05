# InferOS USB

InferOS boots from removable media and runs TinyStories Q5 locally. This recovery build uses an x86-64 Assembly runtime and the UEFI console. The model and tokenizer are bundled in the EFI application.

## Build and verify

Use Python 3.11 or newer, Make, NASM, GNU binutils with the `i386pep` linker, and QEMU with OVMF for the boot tests.

```sh
make release
make test
```

The host build downloads two pinned TinyStories files into `build/checkpoints` and verifies their SHA-256 values. Set `CHECKPOINT` to an existing copy to build offline. The output is `build/inferos-usb-q5.zip`, with a compressed 36 MiB raw GPT/FAT32 USB image, the standalone UEFI file, checksums and German boot instructions. [USB-Startanleitung](docs/USB-START.md)

On Debian, the QEMU tests default to `/usr/share/OVMF/OVMF_CODE_4M.fd` and `OVMF_VARS_4M.fd`. Set `QEMU`, `OVMF_CODE` and `OVMF_VARS` to override those defaults. The tests use disposable images and OVMF variable stores.

## Verified behavior

The USB boots in QEMU with Intel and AMD CPU profiles attached to writable SATA or NVMe test SSDs. Two completions match an independent llama2.c run on the expanded Q5 weights. Both SSDs report zero write operations during the InferOS session, their full image hashes remain identical, and a second boot without the USB reaches the SSD's test EFI application. The embedded model CRC protects against accidental corruption. The firmware remains responsible for USB input, console rendering and power-off. [Compatibility and project status](docs/STATUS.md)

The project specification calls for a native post-handoff kernel and full Qwen4 support. This recovery build implements the portable TinyStories demo. The earlier unpushed Cloud commits were unavailable after the environment restarted.
