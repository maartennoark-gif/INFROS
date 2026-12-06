bits 64
default rel

global efi_main
section .text

%define MAX_PROMPT 63
%define OUTPUT_TOKENS 20
%define SCAN_ESC 23
%include "story_offsets.inc"

; UEFI x64 entry point. The firmware remains active to support its console
; and USB keyboard drivers. Inference code and weights are in this image.
efi_main:
    push rbx
    push rbp
    push rsi
    push rdi
    push r12
    push r13
    push r14
    push r15
    sub rsp, 40
    cld
    mov rax, [rdx + 48]         ; EFI_SYSTEM_TABLE.ConIn
    mov [console_in], rax
    mov rax, [rdx + 64]         ; ConOut
    mov [console_out], rax
    mov rax, [rdx + 88]         ; RuntimeServices
    mov [runtime], rax
    mov rax, [rdx + 96]         ; BootServices
    mov [boot_services], rax
    lea rsi, [intro]
    call print_text
    call verify_model
    jne .corrupt
    lea rsi, [input_hint]
    call print_text
    fninit
    ldmxcsr [normal_mxcsr]
.session:
    lea rsi, [prompt_label]
    call print_text
    xor ebx, ebx
.input:
    call read_key
    jc .return
    cmp dx, SCAN_ESC
    je .shutdown
    cmp ax, 13
    je .generate
    cmp ax, 8
    je .erase
    cmp ax, 32
    jb .input
    cmp ax, 126
    ja .input
    cmp ebx, MAX_PROMPT
    jae .input
    lea rdi, [prompt]
    mov [rdi + rbx], al
    inc ebx
    mov [echo], al
    lea rsi, [echo]
    call print_text
    jmp .input
.erase:
    test ebx, ebx
    jz .input
    dec ebx
    lea rsi, [erase]
    call print_text
    jmp .input
.generate:
    lea rdi, [prompt]
    mov byte [rdi + rbx], 0
    lea rsi, [response_label]
    call print_text
    lea rdi, [prompt]
    call story_encode
    mov r14d, eax
    xor r13d, r13d
    lea r15, [tokens]
.prefill:
    call generation_cancelled
    test eax, eax
    jnz .cancel
    mov edi, [r15 + r13 * 4]
    mov esi, r13d
    call story_forward
    inc r13d
    cmp r13d, r14d
    jb .prefill
    mov r14d, OUTPUT_TOKENS
.next_token:
    mov r15d, eax
    call generation_cancelled
    test eax, eax
    jnz .cancel
    mov eax, r15d
    cmp eax, 1
    je .complete
    cmp eax, 2
    je .complete
    call display_token
    dec r14d
    jz .complete
    mov edi, r15d
    mov esi, r13d
    call story_forward
    inc r13d
    jmp .next_token
.complete:
    lea rsi, [finished]
    call print_text
    jmp .session
.cancel:
    lea rsi, [cancelled]
    call print_text
    jmp .session
.corrupt:
    lea rsi, [model_corrupt]
    call print_text
.shutdown:
    lea rsi, [shutdown]
    call print_text
    mov rax, [runtime]
    mov ecx, 2                  ; EfiResetShutdown, no firmware variable writes
    xor edx, edx
    xor r8d, r8d
    xor r9d, r9d
    call [rax + 104]            ; EFI_RUNTIME_SERVICES.ResetSystem
.return:
    xor eax, eax
    add rsp, 40
    pop r15
    pop r14
    pop r13
    pop r12
    pop rdi
    pop rsi
    pop rbp
    pop rbx
    ret

; Check the embedded data before any of its offsets or values are used.
verify_model:
    lea rsi, [model_data]
    mov ecx, MODEL_BYTES
    mov eax, -1
.byte:
    xor al, [rsi]
    inc rsi
    mov edx, 8
.bit:
    shr eax, 1
    jnc .next
    xor eax, 0xedb88320
.next:
    dec edx
    jnz .bit
    dec ecx
    jnz .byte
    not eax
    cmp eax, MODEL_CRC
    ret

; Output ASCII as UTF-16 through EFI_SIMPLE_TEXT_OUTPUT_PROTOCOL.
print_text:
    sub rsp, 40
    lea rdx, [print_buffer]
    xor ecx, ecx
.next:
    movzx eax, byte [rsi + rcx]
    mov [rdx + rcx * 2], ax
    test eax, eax
    jz .print
    inc ecx
    cmp ecx, 127
    jb .next
    mov word [rdx + 254], 0
.print:
    mov rcx, [console_out]
    call [rcx + 8]
    add rsp, 40
    ret

; Return AX = Unicode character, DX = EFI scan code, CF on firmware error.
read_key:
    sub rsp, 40
.wait:
    mov rcx, 1
    mov rdx, [console_in]
    add rdx, 16                 ; &EFI_SIMPLE_TEXT_INPUT_PROTOCOL.WaitForKey
    lea r8, [event_index]
    mov rax, [boot_services]
    call [rax + 96]             ; EFI_BOOT_SERVICES.WaitForEvent
    test rax, rax
    js .error
    mov rcx, [console_in]
    lea rdx, [efi_key]
    call [rcx + 8]
    test rax, rax
    jz .key
    cmp eax, 6                  ; EFI_NOT_READY after a spurious wake
    je .wait
.error:
    add rsp, 40
    stc
    ret
.key:
    movzx eax, word [efi_key + 2]
    movzx edx, word [efi_key]
    add rsp, 40
    clc
    ret

; Poll once between model steps. Text input is active again at the prompt.
generation_cancelled:
    sub rsp, 40
    mov rcx, [console_in]
    lea rdx, [efi_key]
    call [rcx + 8]             ; EFI_SIMPLE_TEXT_INPUT_PROTOCOL.ReadKeyStroke
    add rsp, 40
    test rax, rax
    jnz .no
    cmp word [efi_key], SCAN_ESC
    sete al
    ret
.no:
    xor eax, eax
    ret

display_token:
    mov ecx, eax
    shl ecx, 4
    lea rdx, [model_data + WEIGHT_VOCAB]
    add rdx, rcx
    mov ecx, [rdx + 4]
    lea rsi, [piece]
    xor eax, eax
.next:
    mov r8b, [rdx + rax + 8]
    cmp r8b, 32
    jb .replace
    cmp r8b, 126
    jbe .store
.replace:
    mov r8b, '?'
.store:
    mov [rsi + rax], r8b
    inc eax
    cmp eax, ecx
    jb .next
    mov byte [rsi + rax], 0
    jmp print_text

%include "inference/tokenize.asm"
%include "inference/story.asm"

section .rdata align=16
intro: db 13, 10, "InferOS USB  |  Offline  |  TinyStories Q5", 13, 10
       db "Enter generates a story. Esc cancels generation or powers off at the prompt.", 13, 10, 0
input_hint: db "Use printable ASCII. An empty prompt starts a new story.", 13, 10, 0
model_corrupt: db "Embedded model checksum failed.", 13, 10, 0
prompt_label: db 13, 10, "Prompt> ", 0
response_label: db 13, 10, "Story > ", 0
finished: db 13, 10, 0
cancelled: db 13, 10, "Generation cancelled.", 13, 10, 0
shutdown: db 13, 10, "Shutting down. Remove the USB drive after power-off.", 13, 10, 0
erase: db 8, " ", 8, 0
normal_mxcsr: dd 0x1f80
align 16, db 0
model_data: incbin "stories-q5.bin"

section .data align=8
relocation_anchor: dq efi_main
console_in: dq 0
console_out: dq 0
runtime: dq 0
boot_services: dq 0
event_index: dq 0
efi_key: dd 0
echo: dw 0
piece: times 9 db 0
prompt: times MAX_PROMPT + 1 db 0
print_buffer: times 128 dw 0
