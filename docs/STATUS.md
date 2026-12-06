# Compatibility and project status

| Platform or feature | Current evidence |
| --- | --- |
| 64-bit UEFI USB boot, AMD CPU profile, NVMe SSD | QEMU q35 with OVMF. Prompt entry, generation, cancellation, a new generation after cancellation, power-off and subsequent SSD boot verified. |
| 64-bit UEFI USB boot, Intel Nehalem CPU profile, SATA SSD | The same sequence verified in QEMU. |
| Fresh Git clone at the root of a FAT32 USB drive | A clone of the supplied Git bundle booted in QEMU with its checked-in EFI file. |
| SSD contents | A writable internal image remained byte-identical across both boots on each profile. QEMU recorded zero writes to the internal image before the USB session shut down. |
| Offline model | TinyStories 260K with packed five-bit matrix rows, a CPU runtime and an embedded BPE vocabulary. The model uses about 200 KiB in the EFI image. |
| Physical hardware and firmware | Pending. UEFI boot, console compatibility and vendor boot policy vary. The firmware controls its own boot bookkeeping. |
| Secure Boot, BIOS, ARM and 32-bit UEFI | Unsupported with this image. The EFI binary is unsigned and targets x86-64. |
| Native drivers after exiting boot services | Pending in the recovery build. The current build uses UEFI input and console services. |
| Qwen4-35B-A3B Abliterated UD-Q5_K_XL | Target model. The complete model, Engram reads and full generation are pending in this build. |
| Internal SSD cache | Deferred. The current runtime has no access to internal filesystems or block device protocols. |

## Storage for the large model

Keep boot files and model data together on removable media. The large Qwen4 model needs a data layout that supports files above the FAT32 per-file limit, or an indexed split format. Use a removable USB SSD for sustained reads and reuse frequently accessed rows in RAM where possible. Exact storage and speed depend on the released model format and will be measured with reproducible tests.

Deletion of an optional internal SSD copy would require writing to the disk. Automatic cleanup could only run during an orderly shutdown and ordinary deletion cannot guarantee physical erasure on an SSD. Until that option exists, sessions use RAM and removable storage.
