
        adrp x9, 0x6b64000
        add x9, x9, 0x690
        ldar x10, [x9]
        cmp x10, #1
        b.eq original_entry
        stp x29, x30, [sp, #-64]!
        stp x19, x20, [sp, #16]
        stp x21, x22, [sp, #32]
        str x0, [sp, #48]
        mov x29, sp
        mov x19, x9
        mrs x22, tpidrro_el0
    retry:
        ldar x9, [x19]
        cmp x9, #1
        b.eq original_after_restore
        cmp x9, x22
        b.eq original_after_restore
        cbnz x9, wait_owner
        ldaxr x9, [x19]
        cbnz x9, clear_retry
        stlxr w10, x22, [x19]
        cbnz w10, retry
        ldr x0, [sp, #48]
        bl original_entry
        str x0, [sp, #56]
        adrp x20, 0x6b63000
        add x20, x20, 0x458
        adrp x21, 0x6b64000
        add x21, x21, 0x690
    next_literal:
        ldr x9, [x20]
        tbz x9, #0, advance_literal
        mov x0, x20
        bl original_entry
    advance_literal:
        add x20, x20, #8
        cmp x20, x21
        b.lo next_literal
        mov x9, #1
        stlr x9, [x19]
        ldr x0, [sp, #56]
        ldp x21, x22, [sp, #32]
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #64
        ret
    clear_retry:
        clrex
        b retry
    wait_owner:
        yield
        b retry
    original_after_restore:
        ldr x0, [sp, #48]
        ldp x21, x22, [sp, #32]
        ldp x19, x20, [sp, #16]
        ldp x29, x30, [sp], #64
    original_entry:
        stp x29, x30, [sp, #-16]!
        b 0x55fdf4
