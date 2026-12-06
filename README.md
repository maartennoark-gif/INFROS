# InferOS USB

InferOS boots from removable media and runs TinyStories Q5 offline. The x86-64 Assembly runtime, model and tokenizer are bundled in [EFI/BOOT/BOOTX64.EFI](EFI/BOOT/BOOTX64.EFI).

## Clone and boot

Clone this repository into the root of an empty FAT32 USB drive, using the final dot in `git clone <repository-url> .`. Select the drive in the PC's one-time UEFI boot menu. The checked-in EFI application makes the checkout ready to boot. [USB boot instructions](docs/USB-START.md)

The build requires a compatible x86-64 UEFI system that accepts unsigned EFI applications. InferOS runs from RAM and does not write to internal disks. [Compatibility and project status](docs/STATUS.md)

## Build and verify

Use Python 3.11 or newer, Make, NASM and GNU binutils with the `i386pep` linker. The boot tests also use Git, mtools, QEMU and OVMF.

```sh
make release
make test
```

The host build downloads two pinned TinyStories files into `build/checkpoints` and verifies their SHA-256 values. Set `CHECKPOINT` to an existing copy to build offline. The release ZIP includes a compressed GPT/FAT32 USB image, the standalone UEFI file, hashes and English instructions.

Run `make refresh-efi` when updating the tracked boot file after an Assembly or model change. Run `make verify-efi` to compare it with a fresh build made using the same toolchain.

On Debian, the QEMU tests default to `/usr/share/OVMF/OVMF_CODE_4M.fd` and `OVMF_VARS_4M.fd`. Set `QEMU`, `OVMF_CODE` and `OVMF_VARS` to override those defaults. The tests use disposable images and OVMF variable stores.

## Contributing

See the [contributor guide](CONTRIBUTING.md) for the test setup and first tasks. GitHub runs the build and USB boot checks on pushes to `main` and on pull requests.

## Verified behavior

The boot tests cover a fresh Git clone on virtual FAT32 media and a raw USB image. They use Intel and AMD CPU profiles beside writable SATA and NVMe test SSDs. Two completions match an independent llama2.c run on the expanded Q5 weights. Both SSD images report zero writes during the InferOS session and retain their original SHA-256 hashes. After the USB drive is removed, the virtual SSD starts its original EFI application. The embedded model CRC protects against accidental corruption. The firmware remains responsible for USB input, console rendering and power-off.

The project specification calls for a native post-handoff kernel and full Qwen4 support. The current build implements the portable TinyStories demo.
