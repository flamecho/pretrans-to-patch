
        stp x29, x30, [sp, #-96]!
        stp x0, x1, [sp, #16]
        stp x2, x3, [sp, #32]
        stp x4, x5, [sp, #48]
        stp x6, x7, [sp, #64]
        mov x29, sp
        ldr x8, [x20, #0x98]
        cbz x8, finish
        ldr w9, [x8, #0x18]
        cmp w9, #6
        b.ne finish
        ldr x9, [x8, #0x38]
        cbz x9, finish
        ldr w10, [x9, #0x10]
        cmp w10, #4
        b.ne finish
        ldr x9, [x9, #0x14]
        movz x10, #0x7e
        movk x10, #0x4b, lsl #16
        movk x10, #0x56, lsl #32
        movk x10, #0x32, lsl #48
        cmp x9, x10
        b.eq localized
        movk x10, #0x33, lsl #48
        cmp x9, x10
        b.ne finish
    localized:
        mov x0, xzr
        bl 0x2126f40
        ldr x8, [x20, #0x98]
        tbz w0, #0, custom
        ldr x1, [x8, #0x40]
        b assign
    custom:
        ldr x1, [x8, #0x48]
    assign:
        cbz x1, finish
        str x1, [x20, #0xb0]
        add x0, x20, #0xb0
        bl 0x55fd30
    finish:
        ldp x6, x7, [sp, #64]
        ldp x4, x5, [sp, #48]
        ldp x2, x3, [sp, #32]
        ldp x0, x1, [sp, #16]
        ldp x29, x30, [sp], #96
        adrp x8, 0x6f56000
        b 0x217e6b8
