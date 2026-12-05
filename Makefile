BUILD ?= build
CHECKPOINT ?= $(BUILD)/checkpoints
NASM ?= nasm
LD = ld
PYTHON ?= python3
BOOT_FILE := EFI/BOOT/BOOTX64.EFI

.PHONY: all release test refresh-efi verify-efi
all: $(BUILD)/inferos-usb.img
release: $(BUILD)/inferos-usb-q5.zip.sha256

$(BUILD)/stories-q5.bin $(BUILD)/story_offsets.inc &: tools/pack_model.py
	$(PYTHON) tools/pack_model.py $(CHECKPOINT) $(BUILD)

$(BUILD)/boot.obj: boot/main.asm inference/tokenize.asm inference/story.asm $(BUILD)/stories-q5.bin $(BUILD)/story_offsets.inc
	$(NASM) -w+error -I$(BUILD)/ -f win64 -o $@ $<

$(BUILD)/BOOTX64.EFI: $(BUILD)/boot.obj
	$(LD) -mi386pep --subsystem 10 --no-insert-timestamp --enable-reloc-section -e efi_main -s -o $@ $<

$(BUILD)/inferos-usb.img: $(BUILD)/BOOTX64.EFI tools/mkimage.py
	$(PYTHON) tools/mkimage.py $< $@

$(BUILD)/inferos-usb-q5.zip: $(BUILD)/inferos-usb.img $(BUILD)/BOOTX64.EFI tools/package.py docs/USB-START.md docs/TINYSTORIES-LICENSE.txt LICENSE
	$(PYTHON) tools/package.py $< $(BUILD)/BOOTX64.EFI $@

$(BUILD)/inferos-usb-q5.zip.sha256: $(BUILD)/inferos-usb-q5.zip
	cd $(BUILD) && sha256sum inferos-usb-q5.zip > inferos-usb-q5.zip.sha256

refresh-efi: $(BUILD)/BOOTX64.EFI
	install -m 0644 $< $(BOOT_FILE)

verify-efi: $(BUILD)/BOOTX64.EFI
	cmp $< $(BOOT_FILE)

test: all
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py' -v
	$(PYTHON) tests/usb_boot.py --image $(BUILD)/inferos-usb.img --model $(BUILD)/stories-q5.bin --clone-source .
