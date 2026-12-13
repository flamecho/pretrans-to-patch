.text
.global beasts_text_entry
beasts_text_entry:
    cbz x0, text_original
    cbz x1, text_original
    ldr w8, [x0, #0x20]
    tbz w8, #31, text_flags_ready
    and w8, w8, #0xffff
    str w8, [x0, #0x20]
text_flags_ready:
    mov x9, x1
    add x10, x1, #2047
    adrp x11, body_return
    add x11, x11, :lo12:body_return
    mov w14, #896
    cmp x30, x11
    b.ne text_scan
    ldrsh w12, [x19, #0x940]
    ldr w11, [x19]
    cmp w11, #6
    sub w13, w12, #14
    csel w12, w13, w12, eq
    cmp w12, #0
    csel w12, w12, wzr, gt
    sub w14, w14, w12
text_scan:
    ldrb w11, [x9]
    cbz w11, text_original
    cmp w11, #0x7e
    b.ne text_scan_next
    ldrb w11, [x9, #1]
    cmp w11, #0x42
    b.ne text_scan_next
    ldrb w11, [x9, #2]
    cmp w11, #0x50
    b.eq text_scan_end
    cmp w11, #0x43
    b.ne text_scan_next
text_scan_end:
    ldrb w11, [x9, #3]
    cmp w11, #0x7e
    b.eq text_marked
text_scan_next:
    add x9, x9, #1
    cmp x9, x10
    b.lo text_scan
text_original:
    sub sp, sp, #0x100
    b native_text_set_continue
text_marked:
    ldr w12, [x0, #0x30]
    ldr w13, [x0, #0x2c]
    cmp w13, #1
    b.eq text_fixed_advance
    mov w15, #2
    cmp w12, w15
    csel w15, w12, w15, gt
    add w15, w15, #48
    add w12, w12, #48
    ldr w13, [x0, #0x50]
    tbz w8, #2, text_size_ready
    mov w13, #48
text_size_ready:
    add w12, w12, w12, lsl #1
    mov w11, #47
    madd w15, w15, w13, w11
    madd w12, w12, w13, w11
    mov w11, #48
    sdiv w15, w15, w11
    sdiv w12, w12, w11
    add w12, w12, w15
    b text_reduce
text_fixed_advance:
    lsl w12, w12, #2
text_reduce:
    cmp w12, #0
    csel w12, w12, wzr, gt
    sub w14, w14, w12
    adrp x11, log_return
    add x11, x11, :lo12:log_return
    cmp x30, x11
    b.ne text_width_ready
    ldr w11, [x19, #0x10b0]
    tst w11, #0x60
    b.ne text_width_ready
    mov w11, #663
    cmp w14, w11
    csel w14, w14, w11, lo
text_width_ready:
    cmp w14, #64
    mov w11, #64
    csel w14, w14, w11, gt
    orr w8, w8, w14, lsl #16
    orr w8, w8, #0x80000000
    str w8, [x0, #0x20]
    stp x19, x30, [sp, #-0x20]!
    mov x19, x0
    sub sp, sp, #0x800
    mov x0, sp
    bl beasts_normalize
    mov x0, x19
    mov x1, sp
    bl text_original
    add sp, sp, #0x800
    ldp x19, x30, [sp], #0x20
    ret

.global beasts_normalize
beasts_normalize:
    add x8, x0, #2047
normalize_next:
    cmp x0, x8
    b.hs normalize_end
    ldrb w9, [x1]
    cbz w9, normalize_end
    cmp w9, #0x23
    b.ne normalize_marker
    ldrb w10, [x1, #1]
    cmp w10, #0x6e
    b.ne normalize_copy
    ldrb w10, [x1, #2]
    cmp w10, #0x7e
    b.ne normalize_copy
    ldrb w10, [x1, #3]
    cmp w10, #0x42
    b.ne normalize_copy
    ldrb w10, [x1, #4]
    cmp w10, #0x43
    b.ne normalize_copy
    ldrb w10, [x1, #5]
    cmp w10, #0x7e
    b.ne normalize_copy
    add x1, x1, #6
    b normalize_next
normalize_marker:
    cmp w9, #0x7e
    b.ne normalize_copy
    ldrb w10, [x1, #1]
    cmp w10, #0x42
    b.ne normalize_copy
    ldrb w10, [x1, #2]
    cmp w10, #0x50
    b.eq normalize_marker_end
    cmp w10, #0x43
    b.ne normalize_copy
normalize_marker_end:
    ldrb w10, [x1, #3]
    cmp w10, #0x7e
    b.ne normalize_copy
    add x1, x1, #4
    b normalize_next
normalize_copy:
    strb w9, [x0], #1
    add x1, x1, #1
    b normalize_next
normalize_end:
    strb wzr, [x0]
    ret

.global beasts_place_entry
beasts_place_entry:
    str d10, [sp, #-0x50]!
    ldr w9, [x0, #0x20]
    tbz w9, #31, place_original
    ldr w10, [x1, #0x78]
    cmp w10, #2
    b.hi place_original
    ldr w9, [x1, #0x60]
    cmp w9, #1
    b.eq place_tracking_ready
    ldr w9, [x1, #0x64]
    mov w10, #2
    cmp w9, w10
    csel w9, w9, w10, gt
    str w9, [x1, #0x64]
place_tracking_ready:
place_original:
    b native_place_continue

.global beasts_punctuation
beasts_punctuation:
    adrp x9, ghp_punctuation_table
    add x9, x9, :lo12:ghp_punctuation_table
    and w10, w1, #0xffffffc0
    and w11, w1, #63
    mov w12, #PUNCTUATION_GROUPS
punct_loop:
    ldr w13, [x9]
    cmp w13, w10
    b.eq punct_found
    add x9, x9, #24
    subs w12, w12, #1
    b.ne punct_loop
    mov w0, wzr
    ret
punct_found:
    ldp x13, x14, [x9, #8]
    lsrv x13, x13, x11
    lsrv x14, x14, x11
    and w13, w13, #1
    and w14, w14, #1
    orr w0, w13, w14, lsl #1
    ret

.global beasts_draw_body
beasts_draw_body:
    ldr w8, [x0, #0x20]
    tbz w8, #31, draw_body_original
    ldr s16, [x0, #0x74]
    ldr s17, [x0, #0x7c]
    fmadd s16, s16, s17, s1
    mov w8, #0x44060000
    fmov s17, w8
    fsub s16, s17, s16
    fmov s17, #8.0
    fminnm s16, s16, s17
    fmov s17, #-24.0
    fmaxnm s16, s16, s17
    fadd s1, s1, s16
draw_body_original:
    b native_draw

.global beasts_draw_log
beasts_draw_log:
    ldr w8, [x0, #0x20]
    tbz w8, #31, draw_log_original
    ldr w8, [x19, #0x10b4]
    tst w8, #0x60
    b.ne draw_log_original
    ldr s16, [x0, #0x74]
    ldr s17, [x0, #0x7c]
    fmul s16, s16, s17
    mov w8, #0x42f40000
    fmov s17, w8
    fsub s16, s17, s16
    movi d17, #0
    fminnm s16, s16, s17
    fmov s17, #-20.0
    fmaxnm s16, s16, s17
    fadd s1, s1, s16
draw_log_original:
    b native_draw

.global beasts_body_anchor
beasts_body_anchor:
    ldr w8, [x19, #0x944]
    ldr x11, [x19, #8]
    cbz x11, body_anchor_return
    ldr w11, [x11, #0x20]
    tbz w11, #31, body_anchor_return
    mov w8, #2
body_anchor_return:
    b native_body_anchor_continue

.global beasts_center_name
beasts_center_name:
    mov x9, x20
    fmov s2, s9
    b center_name

.global beasts_center_name_transition
beasts_center_name_transition:
    mov x9, x19
    fmov s2, s8
center_name:
    cbz x0, center_name_store
    ldr w8, [x0, #0x10]
    cbz w8, center_name_store
    stp x0, x30, [sp, #-0x50]!
    stp x9, x1, [sp, #0x10]
    str x2, [sp, #0x20]
    stp s0, s1, [sp, #0x28]
    str s2, [sp, #0x30]
    add x0, x9, #0x48
    bl native_strlen
    mov w9, #3
    udiv w8, w0, w9
    subs w8, w8, #7
    csel w8, w8, wzr, gt
    ldr x9, [sp, #0x10]
    ldrsh w10, [x9, #0x860]
    ldr w11, [x9, #0x85c]
    add w9, w10, w11
    mov w10, #304
    madd w8, w8, w9, w10
    str w8, [sp, #0x34]
    ldr x0, [sp]
    add x1, sp, #0x38
    add x2, sp, #0x40
    bl native_bounds
    ldr w8, [sp, #0x34]
    sub w9, w8, #80
    scvtf s4, w9
    ldr s2, [sp, #0x38]
    ldr s3, [sp, #0x40]
    fsub s5, s3, s2
    fcmp s5, s4
    b.hi center_name_restore_x
    add w8, w8, #48
    scvtf s0, w8
    fsub s0, s0, s2
    fsub s0, s0, s3
    fmov s4, #0.5
    ldr s5, [sp, #0x30]
    fmadd s0, s0, s4, s5
    b center_name_restore
center_name_restore_x:
    ldr s0, [sp, #0x28]
center_name_restore:
    ldp x9, x1, [sp, #0x10]
    ldr x2, [sp, #0x20]
    ldr s1, [sp, #0x2c]
    ldp x0, x30, [sp], #0x50
center_name_store:
    str s0, [x9, #0x848]
    ret
