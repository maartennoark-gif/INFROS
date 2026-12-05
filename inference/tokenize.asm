section .text

; RAX = token bytes padded with zeroes, EDX = length. Return token or -1.
story_lookup:
    lea r8, [model_data + WEIGHT_VOCAB]
    xor ecx, ecx
.next:
    cmp edx, [r8 + 4]
    jne .skip
    cmp rax, [r8 + 8]
    je .found
.skip:
    add r8, 16
    inc ecx
    cmp ecx, 512
    jb .next
    mov eax, -1
    ret
.found:
    mov eax, ecx
    ret

; RDI = terminated printable ASCII. Return count in EAX, including BOS.
; The longest input fits BOS, a dummy space and one token per source byte.
story_encode:
    push rbx
    push rbp
    push r12
    push r13
    push r14
    push r15
    mov r12, rdi
    lea r13, [tokens]
    lea r14, [model_data + WEIGHT_VOCAB]
    mov dword [r13], 1
    mov r15d, 1
    cmp byte [r12], 0
    je .done
    mov eax, ' '
    mov edx, 1
    call story_lookup
    mov [r13 + 4], eax
    inc r15d
.byte:
    movzx ebx, byte [r12]
    test ebx, ebx
    jz .merge
    mov eax, ebx
    mov edx, 1
    call story_lookup
    lea edx, [rbx + 3]
    cmp eax, -1
    cmove eax, edx
    mov [r13 + r15 * 4], eax
    inc r15d
    inc r12
    jmp .byte
.merge:
    mov ebx, 1                 ; BOS always stays at the front
    mov ebp, -1
    movss xmm0, [negative_infinity]
.pair:
    lea ecx, [rbx + 1]
    cmp ecx, r15d
    jae .replace
    mov eax, [r13 + rbx * 4]
    shl eax, 4
    lea rsi, [r14 + rax]
    mov eax, [r13 + rcx * 4]
    shl eax, 4
    lea rdi, [r14 + rax]
    mov ecx, [rsi + 4]
    mov edx, [rdi + 4]
    add edx, ecx
    cmp edx, 8
    ja .advance
    mov rax, [rdi + 8]
    shl ecx, 3
    shl rax, cl
    or rax, [rsi + 8]
    call story_lookup
    test eax, eax
    js .advance
    mov edx, eax
    shl edx, 4
    movss xmm1, [r14 + rdx]
    ucomiss xmm1, xmm0
    jbe .advance
    movaps xmm0, xmm1
    mov ebp, ebx
    mov r12d, eax
.advance:
    inc ebx
    jmp .pair
.replace:
    test ebp, ebp
    js .done
    mov [r13 + rbp * 4], r12d
    lea rdi, [r13 + rbp * 4 + 4]
    lea rsi, [rdi + 4]
    mov ecx, r15d
    sub ecx, ebp
    sub ecx, 2
    rep movsd
    dec r15d
    jmp .merge
.done:
    mov eax, r15d
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
    ret

section .rdata
negative_infinity: dd 0xff800000

section .bss align=16
tokens: resd MAX_PROMPT + 2
