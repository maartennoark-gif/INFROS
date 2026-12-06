# Boot InferOS from USB

The repository includes `EFI/BOOT/BOOTX64.EFI` with the TinyStories Q5 model and tokenizer built in. The boot PC needs no installation, build tools, internet connection or model download.

## Clone directly onto a USB drive

Use an empty, mounted FAT32 USB drive. If it needs formatting, back up its files first. The clone goes at the **root of the drive** so UEFI can find `EFI/BOOT/BOOTX64.EFI`.

Open a terminal in the root of the USB drive. Clone the repository into the current directory using the final dot.

```sh
git clone "REPOSITORY_URL" .
```

Replace `REPOSITORY_URL` with the URL of the InferOS repository that contains the EFI file. You can also clone from the supplied Git bundle using its full path.

```sh
git clone "/path/to/inferos-usb-source.bundle" .
```

A Git checkout that creates a nested `INFROS` folder puts the EFI file outside the standard boot path. If your system adds a hidden file to an empty drive and Git rejects the destination, you can copy the repository's `EFI` folder to the drive root instead.

## Start and shut down

1. Eject the USB drive and plug it into the target PC.
2. Select the USB drive from the one-time UEFI boot menu. The normal boot order can stay as it is.
3. At the prompt, type a short English phrase and press Enter. Pressing Enter on an empty prompt starts a new story.
4. Tap Escape during generation to cancel and return to the prompt. Press Escape at the prompt to power off. Remove the drive after shutdown and start the PC normally.

If you use the release ZIP, you can copy its `EFI` folder to the root of an existing bootable FAT32 drive. The ZIP also includes `inferos-usb.img.gz` for image writers. Writing the raw image erases the selected drive's existing partition layout. The ZIP's `SHA256SUMS` contains checksums for both compressed and decompressed images.

## Compatibility and storage

InferOS requires **64-bit x86 UEFI**, USB startup and a working UEFI console. The EFI application is unsigned. Secure Boot enforcement, 32-bit UEFI, legacy BIOS and ARM are outside this build's compatibility. Intel and AMD CPU profiles have been tested in QEMU. Physical hardware coverage is pending.

InferOS uses the firmware console for input, output and power-off. The Assembly runtime generates text from RAM and accepts up to 63 printable ASCII characters per prompt. It does not write to the internal SSD, create boot entries or store prompts. Firmware may keep its own boot records.

The current build includes TinyStories Q5. Qwen4 and its Engram storage are still pending. [Compatibility and project status](STATUS.md)
