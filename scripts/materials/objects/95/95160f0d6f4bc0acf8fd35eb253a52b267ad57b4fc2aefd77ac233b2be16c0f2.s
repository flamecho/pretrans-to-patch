/* Helpers are linked into individually checked, unused executable padding.
 * The original glyph placement, newline, UTF-8 and font queries do the work.
 */
.text
.global ghp_text_entry
ghp_text_entry:
    cbz x0, text_original
    cbz x1, text_original
    ldr w8, [x0, #0x20]
    /* Log builders prepend #Color[...] before the complete-message marker.
     * Search only a contiguous leading run of native controls. */
    mov x12, x1
text_probe_marker:
    ldrb w9, [x12]
    cmp w9, #0x7e
    b.ne text_probe_control
    ldrb w9, [x12, #1]
    cmp w9, #0x47
    b.ne text_unmarked
    ldrb w9, [x12, #2]
    cmp w9, #0x46
    cset w14, eq
    b.eq text_probe_marker_end
    cmp w9, #0x48
    b.ne text_unmarked
text_probe_marker_end:
    ldrb w9, [x12, #3]
    cmp w9, #0x7e
    b.ne text_unmarked
    b text_marked
text_probe_control:
    cmp w9, #10
    b.eq text_probe_single
    cmp w9, #13
    b.eq text_probe_single
    cmp w9, #0x23
    b.ne text_unmarked
    ldrb w9, [x12, #1]
    cmp w9, #0x6e
    b.ne text_probe_named
    add x12, x12, #2
    b text_probe_marker
text_probe_single:
    add x12, x12, #1
    b text_probe_marker
text_probe_named:
    add x13, x12, #1
text_probe_bracket:
    ldrb w9, [x13], #1
    cbz w9, text_unmarked
    cmp w9, #0x5b
    b.eq text_probe_control_end
    cmp w9, #0x41
    b.lo text_unmarked
    cmp w9, #0x7a
    b.hi text_unmarked
    b text_probe_bracket
text_probe_control_end:
    ldrb w9, [x13], #1
    cbz w9, text_unmarked
    cmp w9, #0x5d
    b.ne text_probe_control_end
    mov x12, x13
    b text_probe_marker
text_marked:
    and w8, w8, #0xffff
    mov w11, #930
    adrp x9, body_return
    add x9, x9, :lo12:body_return
    cmp x30, x9
    b.ne text_log
    ldrsh w10, [x19, #0x94c]
    cmp w10, #0
    csel w10, w10, wzr, gt
    sub w11, w11, w10
    b text_limit
text_log:
    adrp x9, log_return
    add x9, x9, :lo12:log_return
    cmp x30, x9
    b.ne text_limit
    mov w11, #896
text_limit:
    /* Three normal Chinese advances: ceil(3 * (77 + 6) * 48 / 99). */
    sub w11, w11, #121
    cbz w14, text_clamp_width
    ldr w9, [x0, #0x50]
    cmp w9, #73
    mov w10, #73
    csel w9, w9, w10, lo
    mov w10, #166
    mov w13, #98
    madd w10, w9, w10, w13
    mov w9, #99
    udiv w10, w10, w9
    cmp w10, #121
    mov w9, #121
    csel w10, w10, w9, lo
    add w11, w11, w10
text_clamp_width:
    cmp w11, #64
    mov w10, #64
    csel w11, w11, w10, gt
    orr w8, w8, w11, lsl #16
    orr w8, w8, #0x80000000
    cmp x12, x1
    b.ne text_prefixed
    add x1, x1, #4
    b text_write
text_unmarked:
    tbz w8, #31, text_original
    and w8, w8, #0xffff
text_write:
    str w8, [x0, #0x20]
text_original:
    sub sp, sp, #0x100
    b native_text_set_continue

text_prefixed:
    /* The native setter copies its input. Remove the interior marker in a
     * temporary allocation and keep every leading native control verbatim. */
    str w8, [x0, #0x20]
    stp x19, x30, [sp, #-0x40]!
    stp x20, x21, [sp, #0x10]
    stp x22, x23, [sp, #0x20]
    mov x19, x0
    mov x20, x1
    mov x21, x12
    mov x0, x1
    bl native_strlen
    add x0, x0, #1
    mov w1, #1
    mov w2, wzr
    adrp x3, native_alloc_tag
    add x3, x3, :lo12:native_alloc_tag
    bl native_alloc
    cbz x0, text_prefixed_no_memory
    mov x22, x0
    mov x1, x20
    sub x2, x21, x20
    bl native_memcpy
    sub x0, x21, x20
    add x0, x22, x0
    add x1, x21, #4
    bl native_strcpy
    mov x0, x19
    mov x1, x22
    bl text_original
    mov x23, x0
    mov x0, x22
    bl native_free
    mov x0, x23
    b text_prefixed_return
text_prefixed_no_memory:
    mov x0, x19
    add x1, x21, #4
    bl text_original
text_prefixed_return:
    ldp x22, x23, [sp, #0x20]
    ldp x20, x21, [sp, #0x10]
    ldp x19, x30, [sp], #0x40
    ret

.global ghp_place_entry
ghp_place_entry:
    /* Replay the overwritten original prologue instruction. */
    str d10, [sp, #-0x50]!
    ldr w9, [x0, #0x20]
    tbz w9, #31, place_original
    ldr w10, [x1, #0x78]
    cmp w10, #2
    b.hi place_original
    stp x0, x1, [sp, #-0x80]!
    stp x2, x30, [sp, #0x10]
    stp s0, s1, [sp, #0x20]
    stp x19, x20, [sp, #0x30]
    stp x21, x22, [sp, #0x40]
    stp x23, x24, [sp, #0x50]
    mov x19, x0
    mov x20, x1
    /* Complete Chinese messages need a positive horizontal gap. Change only
     * this parse's state, so repeated setters cannot accumulate tracking.
     * Mode 1 uses an explicit advance and retains its original semantics. */
    ldr w9, [x20, #0x60]
    cmp w9, #1
    b.eq place_spacing_ready
    ldr w9, [x20, #0x64]
    mov w10, #6
    cmp w9, w10
    csel w9, w9, w10, gt
    str w9, [x20, #0x64]
place_spacing_ready:
    ldr x23, [x20, #0x90]
    ldr x23, [x23, #0x10]
    ldr s2, [x20, #0x6c]
    ldr s3, [x20, #0x98]
    fmul s2, s2, s3
    str s2, [sp, #0x2c]
    ldr s3, [x20, #0x10]
    fmadd s3, s0, s2, s3
    str s3, [sp, #0x28]
    ldr x22, [x20, #8]
    mov x0, x23
    mov x1, x22
    add x2, sp, #0x60
    bl native_decode
    ldr w1, [sp, #0x60]
    bl ghp_punctuation
    and w24, w0, #2
    /* Closing punctuation keeps its native full glyph width but needs no
     * additional tracking. This prevents enlarged punctuation clusters from
     * forcing a lone opening quote onto the preceding line. */
    tbz w0, #0, place_current_spacing_ready
    ldr w9, [x20, #0x60]
    cmp w9, #1
    b.eq place_current_spacing_ready
    ldr w9, [x20, #0x64]
    cmp w9, #6
    b.gt place_current_spacing_ready
    str wzr, [x20, #0x64]
place_current_spacing_ready:
    ldr w9, [x20, #0x64]
    str w9, [sp, #0x74]
    ldr w21, [sp, #0x64]
    /* Width of the preceding glyph is needed for fixed-advance fonts. */
    ldr s2, [sp, #0x20]
    str s2, [sp, #0x78]
place_next:
    add x22, x22, w21, uxtw
place_skip_control:
    ldrb w9, [x22]
    cmp w9, #0x23
    b.ne place_decode_next
    ldrb w9, [x22, #1]
    cmp w9, #0x6e
    b.eq place_compare
    mov x21, x22
place_control_loop:
    ldrb w9, [x21], #1
    cbz w9, place_compare
    cmp w9, #0x5d
    b.ne place_control_loop
    mov x22, x21
    b place_skip_control
place_decode_next:
    mov x0, x23
    mov x1, x22
    add x2, sp, #0x60
    bl native_decode
    cbnz w0, place_compare
    ldr w1, [sp, #0x60]
    bl ghp_punctuation
    orr w9, w0, w24
    and w9, w9, #3
    cbz w9, place_compare
    mov w24, wzr
    and w9, w0, #1
    str w9, [sp, #0x7c]
    ldr w1, [sp, #0x60]
    mov x0, x23
    add x2, sp, #0x68
    add x3, sp, #0x6c
    bl native_size
    cbz w0, place_compare
    ldr w9, [sp, #0x68]
    scvtf s4, w9
    ldr w9, [x20, #0x60]
    ldr w10, [sp, #0x74]
    scvtf s5, w10
    /* Predict the advance of the preceding glyph, then remember the next
     * glyph's spacing for a following member of the punctuation cluster. */
    cmp w9, #1
    b.eq place_next_spacing_ready
    cmp w10, #6
    b.gt place_next_spacing_ready
    ldr w11, [sp, #0x7c]
    cmp w11, #0
    mov w10, #6
    csel w10, wzr, w10, ne
place_next_spacing_ready:
    str w10, [sp, #0x74]
    ldr s6, [sp, #0x78]
    cmp w9, #0
    b.ne place_variable
    ldr w10, [x20, #0x40]
    scvtf s7, w10
    fsub s7, s7, s6
    fadd s5, s5, s7
place_variable:
    /* Native mode 1 uses an unscaled, explicit spacing advance. */
    cmp w9, #1
    b.ne place_scaled
    ldr s2, [sp, #0x2c]
    fmul s6, s6, s2
    fsub s5, s5, s6
    fmul s4, s4, s2
    fadd s5, s5, s4
    b place_accumulate
place_scaled:
    fadd s5, s5, s4
    ldr s2, [sp, #0x2c]
    fmul s5, s5, s2
place_accumulate:
    ldr s3, [sp, #0x28]
    fadd s3, s3, s5
    str s3, [sp, #0x28]
    ldr w9, [sp, #0x68]
    scvtf s2, w9
    str s2, [sp, #0x78]
    ldr w21, [sp, #0x64]
    b place_next
place_compare:
    ldr s2, [x20, #0x10]
    ldr s3, [x20, #0x18]
    fcmp s2, s3
    b.eq place_restore
    ldr w9, [x19, #0x20]
    ubfx w9, w9, #16, #15
    scvtf s2, w9
    ldr s3, [sp, #0x28]
    fcmp s3, s2
    b.ls place_restore
    mov x0, x19
    mov x1, x20
    bl native_newline
    mov x0, x19
    mov x1, x20
    bl native_line_start
place_restore:
    ldp x23, x24, [sp, #0x50]
    ldp x21, x22, [sp, #0x40]
    ldp x19, x20, [sp, #0x30]
    ldp s0, s1, [sp, #0x20]
    ldp x2, x30, [sp, #0x10]
    ldp x0, x1, [sp], #0x80
place_original:
    b native_place_continue

.global ghp_punctuation
ghp_punctuation:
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

.global ghp_name_text_entry
ghp_name_text_entry:
    /* Name-entry labels and editable names use one opaque dark color for
     * both native fill and outline, independent of the global pink/white
     * color 7. Postprocess this object's glyphs without changing shared
     * font palettes, controller state, or entered text. */
    stp x19, x30, [sp, #-0x20]!
    mov x19, x0
    bl native_text_set
    cbz x19, name_text_return
    ldr x8, [x19]
    cbz x8, name_text_return
    ldr w9, [x19, #0x10]
    cbz w9, name_text_return
    mov w10, #-1
    mov w11, #0x44ff
    movk w11, #0x3434, lsl #16
name_text_color:
    stp w10, w11, [x8, #0x38]
    add x8, x8, #0x50
    subs w9, w9, #1
    b.ne name_text_color
name_text_return:
    ldp x19, x30, [sp], #0x20
    ret

.global ghp_line_pitch
ghp_line_pitch:
    ldr w9, [x0, #0x20]
    tbz w9, #31, line_pitch_original
    ldr w9, [x1, #0x60]
    cmp w9, #1
    b.eq line_pitch_original
    add w8, w8, #16
line_pitch_original:
    scvtf s2, w8
    b native_line_pitch_continue

.global ghp_text_bounds
ghp_text_bounds:
    ldr w8, [x19, #0x20]
    tbz w8, #31, text_bounds_original
    ldr w8, [sp, #0x80]
    cmp w8, #2
    b.hi text_bounds_original
    ldr w8, [x19, #0x14]
    cmp w8, #1
    b.ls text_bounds_original
    ldp s0, s1, [sp, #0x18]
    ldr s2, [sp, #0x20]
    fcmp s0, s2
    b.ne text_bounds_original
    ldr w8, [sp, #0x4c]
    scvtf s2, w8
    ldr s3, [sp, #0x78]
    fmul s2, s2, s3
    ldr s3, [sp, #0xa0]
    fmadd s1, s2, s3, s1
    ldr s0, [x19, #0x74]
    fmaxnm s0, s0, s1
    str s0, [x19, #0x74]
text_bounds_original:
    mov x8, #0x3f8000003f800000
    b native_text_bounds_continue

.global ghp_novel_advance
ghp_novel_advance:
    fmadd s11, s0, s1, s10
    stp x9, x30, [sp, #-0x10]!
    mov x0, x19
    bl ghp_novel_measure
    mov w23, w0
    cbz w0, novel_advance_return
    fmaxnm s11, s11, s0
novel_advance_return:
    ldp x9, x30, [sp], #0x10
    ret

.global ghp_novel_gap
ghp_novel_gap:
    ldr s0, [x8]
    cbz w23, novel_gap_return
    cmp x8, x21
    b.ne novel_default_gap
    movi d1, #0
    fmaxnm s0, s0, s1
    ret
novel_default_gap:
    mov w10, #0x42200000
    fmov s1, w10
    fmaxnm s0, s0, s1
novel_gap_return:
    ret

ghp_novel_measure:
    cbz x0, novel_measure_none
    stp x29, x30, [sp, #-0x10]!
    mov x1, x0
    adrp x8, native_novel_manager
    ldr x8, [x8, :lo12:native_novel_manager]
    ldr x0, [x8]
    bl native_novel_find
    ldp x29, x30, [sp], #0x10
    cbz x0, novel_measure_none
    ldr x8, [x0, #0x38]
    cbz x8, novel_measure_none
    ldr w9, [x8, #0x20]
    tbz w9, #31, novel_measure_none
    ldr s0, [x8, #0x74]
    ldr s1, [x8, #0x6c]
    movi d2, #0
    fminnm s1, s1, s2
    fsub s0, s0, s1
    mov w0, #1
    ret
novel_measure_none:
    mov w0, wzr
    ret

.global ghp_novel_restore_begin
ghp_novel_restore_begin:
    str xzr, [x0, #0x60]
    mov w28, wzr
    b native_restore_begin_continue

.global USER_SUPPLIED_GITHUB_TOKEN
USER_SUPPLIED_GITHUB_TOKEN:
    fmov s2, w28
    fadd s1, s1, s2
    b native_novel_position

.global USER_SUPPLIED_GITHUB_TOKEN
USER_SUPPLIED_GITHUB_TOKEN:
    stp x0, x30, [sp, #-0x20]!
    str s0, [sp, #0x10]
    ldrb w8, [x19, #0x10]
    cbnz w8, novel_restore_original
    bl ghp_novel_measure
    cbz w0, novel_restore_original
    str s0, [sp, #0x14]
    ldrb w8, [x19, #0x44]
    tbnz w8, #1, novel_restore_extent
    mov x0, x22
    add x1, sp, #0x18
    bl native_next_space
    tbnz w0, #0, novel_restore_explicit
    add x8, x19, #0x40
    b novel_restore_gap
novel_restore_explicit:
    add x8, sp, #0x18
novel_restore_gap:
    stp x21, x23, [sp, #-0x10]!
    add x21, sp, #0x28
    mov w23, #1
    bl ghp_novel_gap
    ldp x21, x23, [sp], #0x10
    ldr s1, [sp, #0x14]
    fadd s0, s0, s1
    b novel_restore_compare
novel_restore_extent:
    ldr s0, [sp, #0x14]
novel_restore_compare:
    ldr s2, [x22, #0x20c]
    fmaxnm s1, s0, s2
    fsub s2, s1, s2
    fmov s3, w28
    fadd s3, s3, s2
    fmov w28, s3
    b novel_restore_return
novel_restore_original:
    ldr s1, [x22, #0x20c]
novel_restore_return:
    ldr s0, [sp, #0x10]
    ldp x0, x30, [sp], #0x20
    str s1, [sp, #4]
    b native_novel_extent
