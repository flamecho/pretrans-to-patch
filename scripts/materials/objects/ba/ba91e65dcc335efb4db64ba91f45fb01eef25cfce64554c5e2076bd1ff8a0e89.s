
        cbz x8, legacy
        ldr w9, [x8, #0x18]
        cmp w9, #6
        b.ne legacy
        ldr x9, [x8, #0x38]
        cbz x9, legacy
        ldr w10, [x9, #0x10]
        cmp w10, #4
        b.ne legacy
        ldr x9, [x9, #0x14]
        movz x10, #0x7e
        movk x10, #0x4b, lsl #16
        movk x10, #0x56, lsl #32
        movk x10, #0x32, lsl #48
        cmp x9, x10
        b.ne legacy
        mov w9, #2
        cmp w9, #2
        b 0x217e9dc
    legacy:
        cmp w23, #2
        b 0x217e9dc
