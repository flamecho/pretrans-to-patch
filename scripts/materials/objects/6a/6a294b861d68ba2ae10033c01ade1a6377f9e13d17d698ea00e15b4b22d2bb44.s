distorted_measure:
    fmul s9, s1, s2
    ldrh w11, [x20]
    mov w12, #0x6a5c
    cmp w11, w12
    b.ne measure_done
    movz w11, #0xc28f
    movk w11, #0x3f95, lsl #16
    fmov s4, w11
    fmul s8, s8, s4
    fmul s9, s9, s4
measure_done:
    b measure_continue

distorted_dialogue_quad:
    ldr x8, [sp, #0x28]
    adr x9, full_return
    cmp x8, x9
    b.eq quad_check_marker
    adr x9, half_return
    cmp x8, x9
    b.ne glyph_quad
quad_check_marker:
    ldr x9, [sp, #0x70]
    ldrh w8, [x9]
    mov w9, #0x6a5c
    cmp w8, w9
    b.ne glyph_quad
    orr w2, w2, #0x40000000
    b glyph_quad

distorted_quad_width:
    lsr w17, w2, #16
    cmp w17, #0x4000
    b.ne stock_quad_width
    cmp w6, w7
    fcsel s1, s8, s11, eq
    b quad_width_continue
stock_quad_width:
    sxth w17, w2
    scvtf s1, w17
    b quad_width_continue

distorted_quad_height:
    lsr w17, w2, #16
    cmp w17, #0x4000
    b.ne stock_quad_height
    fmov s1, s9
    b quad_height_continue
stock_quad_height:
    sxth w17, w3
    scvtf s1, w17
    b quad_height_continue

distorted_full_fit:
    mov w7, #1
    b check_marker
distorted_half_fit:
    mov w7, #0
check_marker:
    ldrb w0, [x20]
    cmp w0, #0x5c
    b.ne original_fit
    ldrb w0, [x20, #1]
    cmp w0, #0x6a
    b.ne original_fit
    ldr x0, [sp, #0x78]
    cmp x0, #2
    b.hi original_fit
    ldrsb w0, [x19, #0x1ba]
    scvtf s6, w0
    fadd s6, s8, s6
    fcvtzs w0, s6
    scvtf s6, w0
    mov w0, #27
    scvtf s7, w0
    fmul s6, s6, s7
    fadd s6, s6, s8
    mov w0, #2
    scvtf s7, w0
    fsub s4, s6, s7
    fmov s2, s0
    cbz w7, init_half
    fadd s2, s2, s5
    fmov s3, s8
    b init_run
init_half:
    fmov s3, s11
init_run:
    fcmp s2, s4
    b.gt force_break
    tst w23, #0xffff
    b.eq fits
    ldrsb w5, [x19, #0x1ba]
    scvtf s5, w5
    and w1, w8, #0xff
    and w2, w9, #0xff
    mov w3, w7
    cbnz w7, first_class
    mov w2, wzr
first_class:
    bl punctuation_class
    mov w4, w6
    add x0, x20, x25
    add x0, x0, x7
check_next:
    ldrb w1, [x0], #1
    cmp w1, #0x20
    b.lo fits
    cmp w1, #0x5c
    b.eq fits
    cmp w1, #0x40
    b.eq fits
    cmp w1, #0x23
    b.eq fits
    cmp w1, #0x7c
    b.eq fits
    mov w3, wzr
    mov w2, wzr
    mov w5, #-0x60
    cmp w5, w1, sxtb
    b.gt next_full
    add w5, w1, #0x20
    and w5, w5, #0xff
    cmp w5, #0xa
    b.hi next_class
next_full:
    ldrb w2, [x0], #1
    cbz w2, fits
    mov w3, #1
next_class:
    bl punctuation_class
    tbnz w4, #1, add_next
    tbz w6, #0, fits
add_next:
    mov w4, w6
    fadd s6, s3, s5
    fcvtzs w5, s6
    scvtf s6, w5
    fsub s6, s6, s3
    fadd s2, s2, s6
    cbz w3, next_half
    fmov s3, s8
    b next_width
next_half:
    fmov s3, s11
next_width:
    fadd s2, s2, s3
    fcmp s2, s4
    b.gt force_break
    b check_next
fits:
    cbz w7, half_draw
    b full_draw
force_break:
    cbz w7, half_break
    b full_break
original_fit:
    cbz w7, original_half
    fcmp s0, s10
    b full_fit_continue
original_half:
    fcmp s0, s1
    b half_fit_continue

punctuation_class:
    mov w6, wzr
    cbz w3, ascii_class
    cmp w1, #0x81
    b.ne classification_done
    sub w16, w2, #0x40
    cmp w16, #64
    b.hs wide_high
    movz x17, #:abs_g0_nc:wide_close
    movk x17, #:abs_g1_nc:wide_close
    movk x17, #:abs_g2_nc:wide_close
    movk x17, #:abs_g3:wide_close
    lsr x17, x17, x16
    and w6, w17, #1
    movz x17, #:abs_g0_nc:wide_open
    movk x17, #:abs_g1_nc:wide_open
    movk x17, #:abs_g2_nc:wide_open
    movk x17, #:abs_g3:wide_open
    lsr x17, x17, x16
    b finish_open
wide_high:
    cmp w2, #0x93
    cset w6, eq
    b classification_done
ascii_class:
    cmp w1, #0x40
    b.hs ascii_high
    movz w17, #:abs_g0_nc:ascii_close_low
    movk w17, #:abs_g1:ascii_close_low
    lsr w17, w17, w1
    and w6, w17, #1
    cmp w1, #0x28
    cset w17, eq
    b finish_open
ascii_high:
    bic w16, w1, #0x20
    cmp w16, #0x5d
    cset w6, eq
    cmp w16, #0x5b
    cset w17, eq
finish_open:
    bfi w6, w17, #1, #1
classification_done:
    ret
