bits 64
default rel

global efi_main
section .text

efi_main:
    push rbx
    sub rsp, 32
    mov rbx, [rdx + 88]
    mov rcx, [rdx + 64]
    lea rdx, [marker]
    call [rcx + 8]
    mov ecx, 2
    xor edx, edx
    xor r8d, r8d
    xor r9d, r9d
    call [rbx + 104]
    xor eax, eax
    add rsp, 32
    pop rbx
    ret

section .rdata
marker: dw __utf16__("ORIGINAL SSD BOOTED"), 13, 10, 0

section .data
relocation_anchor: dq efi_main
