section .text
%define DIM 64
%define HIDDEN 172
%define LAYERS 5
%define KV 32
%define HEAD_DIM 8
%define CONTEXT 128
%define CACHE_LAYER (CONTEXT * KV * 4)
%define Q5_ROW(n) (4 + 5 * (((n) + 7) / 8))

; RDX = packed row, ECX = columns. Expand integers into one 176-byte row.
story_unpack:
    push rdi
    lea rdi, [unpacked]
    lea r9d, [rcx + 7]
    shr r9d, 3
    lea r10, [rdx + 4]
.group:
    mov eax, [r10]
    movzx r11d, byte [r10 + 4]
    shl r11, 32
    or rax, r11
%assign column 0
%rep 8
    mov r11b, al
    shl r11b, 3
    sar r11b, 3
    mov [rdi + column], r11b
    shr rax, 5
%assign column column + 1
%endrep
    add r10, 5
    add rdi, 8
    dec r9d
    jnz .group
    pop rdi
    ret

; RDI = output, RSI = input, RDX = rows, ECX = columns, R8D = rows.
story_matmul:
    lea eax, [rcx + 7]
    shr eax, 3
    lea eax, [rax + rax * 4 + 4]
    push rbx
    mov ebx, eax
.row:
    call story_unpack
    lea r10, [unpacked]
    xorps xmm0, xmm0
    movss xmm2, [rdx]
    xor eax, eax
.column:
    movsx r11d, byte [r10 + rax]
    cvtsi2ss xmm1, r11d
    mulss xmm1, xmm2
    mulss xmm1, [rsi + rax * 4]
    addss xmm0, xmm1
    inc eax
    cmp eax, ecx
    jb .column
    movss [rdi], xmm0
    add rdi, 4
    add rdx, rbx
    dec r8d
    jnz .row
    pop rbx
    ret

; RDI = output, RSI = input, RDX = gain.
story_rms:
    xor ecx, ecx
    xorps xmm0, xmm0
.square:
    movss xmm1, [rsi + rcx * 4]
    mulss xmm1, xmm1
    addss xmm0, xmm1
    inc ecx
    cmp ecx, DIM
    jb .square
    mulss xmm0, [inverse_dim]
    addss xmm0, [epsilon]
    sqrtss xmm0, xmm0
    movss xmm2, [one]
    divss xmm2, xmm0
    xor ecx, ecx
.gain:
    movss xmm0, [rsi + rcx * 4]
    mulss xmm0, xmm2
    mulss xmm0, [rdx + rcx * 4]
    movss [rdi + rcx * 4], xmm0
    inc ecx
    cmp ecx, DIM
    jb .gain
    ret

; exp(x) from the integral and fractional parts of x*log2(e).
story_exp:
    movss [exp_arg], xmm0
    fld dword [exp_arg]
    fldl2e
    fmulp
    fld st0
    frndint
    fxch st1
    fsub st0, st1
    f2xm1
    fld1
    faddp
    fscale
    fstp st1
    fstp dword [exp_arg]
    movss xmm0, [exp_arg]
    ret

; Rotate RDI in pairs. ECX = elements, R13D = position, R14 = weights.
story_rotate:
    mov eax, r13d
    shl eax, 4
    lea r8, [r14 + rax + WEIGHT_COS]
    lea r9, [r14 + rax + WEIGHT_SIN]
    xor eax, eax
.pair:
    mov edx, eax
    and edx, HEAD_DIM - 1
    movss xmm0, [rdi + rax * 4]
    movss xmm1, [rdi + rax * 4 + 4]
    movss xmm2, [r8 + rdx * 2]
    movss xmm3, [r9 + rdx * 2]
    movaps xmm4, xmm0
    movaps xmm5, xmm1
    mulss xmm4, xmm2
    mulss xmm5, xmm3
    subss xmm4, xmm5
    mulss xmm0, xmm3
    mulss xmm1, xmm2
    addss xmm0, xmm1
    movss [rdi + rax * 4], xmm4
    movss [rdi + rax * 4 + 4], xmm0
    add eax, 2
    cmp eax, ecx
    jb .pair
    ret

; One GQA score vector and weighted-value sum at a time.
story_attention:
    push rbx
    push rbp
    xor ebx, ebx
.head:
    mov eax, ebx
    shl eax, 5
    lea r8, [query]
    add r8, rax
    lea r9, [norm]
    add r9, rax
    mov ebp, ebx
    shr ebp, 1
    shl ebp, 5
    lea rdi, [scores]
    mov rdx, [key_layer]
    add rdx, rbp
    xor ecx, ecx
    movss xmm3, [negative_infinity]
.time:
    xor esi, esi
    xorps xmm0, xmm0
.dot:
    movss xmm1, [r8 + rsi * 4]
    mulss xmm1, [rdx + rsi * 4]
    addss xmm0, xmm1
    inc esi
    cmp esi, HEAD_DIM
    jb .dot
    divss xmm0, [sqrt_head]
    maxss xmm3, xmm0
    movss [rdi + rcx * 4], xmm0
    add rdx, KV * 4
    inc ecx
    cmp ecx, r13d
    jbe .time
    xor ecx, ecx
    xorps xmm2, xmm2
.softmax:
    movss xmm0, [rdi + rcx * 4]
    subss xmm0, xmm3
    call story_exp
    movss [rdi + rcx * 4], xmm0
    addss xmm2, xmm0
    inc ecx
    cmp ecx, r13d
    jbe .softmax
    mov rdx, [value_layer]
    add rdx, rbp
    xorps xmm3, xmm3
    xorps xmm4, xmm4
    xor ecx, ecx
.combine:
    movss xmm0, [rdi + rcx * 4]
    divss xmm0, xmm2
    shufps xmm0, xmm0, 0
    movups xmm1, [rdx]
    movups xmm5, [rdx + 16]
    mulps xmm1, xmm0
    mulps xmm5, xmm0
    addps xmm3, xmm1
    addps xmm4, xmm5
    add rdx, KV * 4
    inc ecx
    cmp ecx, r13d
    jbe .combine
    movups [r9], xmm3
    movups [r9 + 16], xmm4
    inc ebx
    cmp ebx, DIM / HEAD_DIM
    jb .head
    pop rbp
    pop rbx
    ret

; Add the projected vector to the residual.
story_residual:
    lea rdi, [state]
    lea rsi, [projection]
    xor ecx, ecx
.next:
    movups xmm0, [rdi + rcx]
    movups xmm1, [rsi + rcx]
    addps xmm0, xmm1
    movups [rdi + rcx], xmm0
    add ecx, 16
    cmp ecx, DIM * 4
    jb .next
    ret

%macro project 3
    imul eax, r12d, %3 * Q5_ROW(%2)
    lea rdx, [r14 + rax + WEIGHT_%1]
    mov ecx, %2
    mov r8d, %3
    call story_matmul
%endmacro

; EDI = token, ESI = position (< CONTEXT). Return the greedy token ID.
story_forward:
    push r12
    push r13
    push r14
    mov r13d, esi
    lea r14, [model_data]
    imul eax, edi, Q5_ROW(DIM)
    lea rdx, [r14 + rax + WEIGHT_EMBED]
    mov ecx, DIM
    call story_unpack
    lea r10, [unpacked]
    lea rdi, [state]
    movss xmm2, [rdx]
    xor eax, eax
.embedding:
    movsx r11d, byte [r10 + rax]
    cvtsi2ss xmm0, r11d
    mulss xmm0, xmm2
    movss [rdi + rax * 4], xmm0
    inc eax
    cmp eax, DIM
    jb .embedding
    xor r12d, r12d
.layer:
    lea rdi, [norm]
    lea rsi, [state]
    imul eax, r12d, DIM * 4
    lea rdx, [r14 + rax + WEIGHT_ATT_GAIN]
    call story_rms

    imul eax, r12d, CACHE_LAYER
    lea rdi, [key_cache]
    add rdi, rax
    mov [key_layer], rdi
    lea rdi, [value_cache]
    add rdi, rax
    mov [value_layer], rdi
    imul eax, r13d, KV * 4
    add rdi, rax
    mov [value_pos], rdi
    mov rdi, [key_layer]
    add rdi, rax
    mov [key_pos], rdi

    lea rsi, [norm]
    lea rdi, [query]
    project QUERY, DIM, DIM
    mov rdi, [key_pos]
    project KEY, DIM, KV
    mov rdi, [value_pos]
    project VALUE, DIM, KV

    lea rdi, [query]
    mov ecx, DIM
    call story_rotate
    mov rdi, [key_pos]
    mov ecx, KV
    call story_rotate
    call story_attention
    lea rdi, [projection]
    lea rsi, [norm]
    project ATT_OUT, DIM, DIM
    call story_residual

    lea rdi, [norm]
    lea rsi, [state]
    imul eax, r12d, DIM * 4
    lea rdx, [r14 + rax + WEIGHT_FFN_GAIN]
    call story_rms
    lea rdi, [gate]
    lea rsi, [norm]
    project GATE, DIM, HIDDEN
    lea rdi, [up]
    project UP, DIM, HIDDEN
    lea rdi, [gate]
    lea rsi, [up]
    xor ecx, ecx
.activate:
    movss xmm4, [rdi + rcx * 4]
    movd eax, xmm4
    xor eax, 0x80000000
    movd xmm0, eax
    call story_exp
    addss xmm0, [one]
    movss xmm1, [one]
    divss xmm1, xmm0
    mulss xmm4, xmm1
    mulss xmm4, [rsi + rcx * 4]
    movss [rdi + rcx * 4], xmm4
    inc ecx
    cmp ecx, HIDDEN
    jb .activate
    lea rdi, [projection]
    lea rsi, [gate]
    project DOWN, HIDDEN, DIM
    call story_residual
    inc r12d
    cmp r12d, LAYERS
    jb .layer

    lea rdi, [norm]
    lea rsi, [state]
    lea rdx, [r14 + WEIGHT_FINAL_GAIN]
    call story_rms
    lea rdi, [logits]
    mov rdx, r14
    lea rsi, [norm]
    mov ecx, DIM
    mov r8d, 512
    call story_matmul

    lea rdi, [logits]
    xor ecx, ecx
    xor eax, eax
    movss xmm0, [negative_infinity]
.best:
    movss xmm1, [rdi + rcx * 4]
    ucomiss xmm1, xmm0
    cmova eax, ecx
    maxss xmm0, xmm1
    inc ecx
    cmp ecx, 512
    jb .best
    pop r14
    pop r13
    pop r12
    ret

section .rdata align=4
one: dd 1.0
inverse_dim: dd 0.015625
epsilon: dd 0.00001
sqrt_head: dd 2.8284271247461903

section .bss align=16
state: resd DIM
norm: resd DIM
projection: resd DIM
query: resd DIM
gate: resd HIDDEN
up: resd HIDDEN
scores: resd CONTEXT
logits: resd 512
exp_arg: resd 1
alignb 8
key_layer: resq 1
value_layer: resq 1
key_pos: resq 1
value_pos: resq 1
unpacked: resb ((HIDDEN + 7) / 8) * 8
key_cache: resb LAYERS * CACHE_LAYER
value_cache: resb LAYERS * CACHE_LAYER
