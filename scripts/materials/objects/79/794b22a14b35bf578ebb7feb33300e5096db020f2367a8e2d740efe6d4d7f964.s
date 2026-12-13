.global mouju_prompt_anchor
mouju_prompt_anchor:
    ldr x8, [x20]
    adrp x9, center_marker
    add x9, x9, :lo12:center_marker
    ldr x9, [x9]
    cmp x8, x9
    b.ne left_anchor
    ldur s2, [x25, #-0x94]
    fcmp s2, #0.0
    b.le screen_anchor
    fmov s4, #0.5
    fmul s2, s2, s4
left_anchor:
    fadd s0, s0, s2
    b native_prompt_resume
screen_anchor:
    mov w8, #320
    scvtf s0, w8
    b native_prompt_resume
