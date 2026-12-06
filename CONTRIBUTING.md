# Contributing to InferOS

InferOS is an offline, USB-bootable inference project. You can contribute to the runtime, compatibility tests or documentation. The test suite runs on disposable virtual machines.

## Run the checks

On Debian 13, install `binutils`, `ca-certificates`, `git`, `make`, `mtools`, `nasm`, `ovmf`, `python3` and `qemu-system-x86`. Clone the repository and run the following from the checkout.

```sh
make verify-efi release
make test
```

The build verifies the pinned TinyStories inputs by SHA-256. It downloads them on first use. To build with an existing copy, set `CHECKPOINT=/path/to/checkpoints`. If you change the Assembly or model packing, run `make refresh-efi` and include the updated `EFI/BOOT/BOOTX64.EFI` in your pull request. The checked-in EFI is what a user boots from a fresh clone.

## Pick a first change

| Area | A useful first contribution |
| --- | --- |
| USB and firmware compatibility | Add a repeatable emulator configuration and record the result in the compatibility table. |
| Console and documentation | Reproduce an input problem or clarify a step in the USB guide. For a runtime fix, add a test that shows the behavior. |
| Inference | Compare token IDs for an additional prompt with an independent reference and document the expected output. |

Use an issue to share a reproducible problem or discuss a larger design. In a pull request, describe the observed behavior, what changed, and how you tested it. Keep repository text and runtime prompts in English. [Compatibility and project status](docs/STATUS.md)

## Test boundaries

Use the disposable QEMU images for development. The boot tests check generation from the USB, the internal SSD's write counters and hash, and reboot from that SSD after the virtual USB is removed. Preserve that behavior when changing boot or storage code. In a hardware report, include the CPU architecture, firmware version, boot mode and observed behavior. Keep device serial numbers and personal data out of reports.
