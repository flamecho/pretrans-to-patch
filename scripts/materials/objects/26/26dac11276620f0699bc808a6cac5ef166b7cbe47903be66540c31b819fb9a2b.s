
        stp x29, x30, [sp, #-64]!
        stp x19, x20, [sp, #16]
        stp x0, x2, [sp, #32]
        mov x29, sp
        mov x19, x1
        cbz x19, legacy
        ldr w8, [x19, #0x10]
        cmp w8, #3
        b.lt legacy
        mov w20, wzr
        add x9, x19, #0x14
    scan:
        ldrh w10, [x9, x20, lsl #1]
        cmp w10, #0xe000
        b.eq found
        add w20, w20, #1
        cmp w20, w8
        b.lo scan
        b legacy
    found:
        cbz w20, legacy
        sub w8, w8, #1
        cmp w20, w8
        b.hs legacy
        mov x0, x19
        mov w1, wzr
        mov w2, w20
        mov x3, xzr
        bl 0x42a5940
        mov x25, x0
        mov x0, x19
        add w1, w20, #1
        mov x2, xzr
        bl 0x42a8600
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #64
        ret
    legacy:
        ldp x0, x2, [sp, #32]
        mov x1, x19
        mov x3, xzr
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #64
        b 0x1cfefe0
