#include "miyako_vm.h"
#include <limits.h>
#include <string.h>

static int fail(MiyakoVm *vm, int error, const MiyakoInstruction *row) {
    vm->error = error;
    vm->error_position = row ? row->position : vm->position;
    vm->error_opcode = row ? row->op : -1;
    return error;
}

static int flag_bank(int bank) {
    switch (bank) { case 90: return 0; case 95: return 1; case 97: return 2;
                    case 98: return 3; case 100: return 4; default: return -1; }
}

unsigned miyako_vm_flag_capacity(int bank) {
    switch (bank) {
    case 95: return 256;
    case 90: return 1024;
    case 97: return 640;
    case 98: return 1024;
    case 100: return 100;
    default: return 0;
    }
}

int miyako_vm_get(MiyakoVm *vm, int bank, int index, int32_t *value) {
    if (!vm || !value || index < 0) return -1;
    if (bank >= 0 && bank < 10 && index < 100) {
        *value = vm->variables[bank * 100 + index]; return 0;
    }
    if (bank >= 200 && bank < 210 && index < 97) {
        const uint8_t *p = vm->variables + (bank - 200) * 100 + index;
        *value = (int32_t)(((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | p[3]);
        return 0;
    }
    int f = flag_bank(bank);
    if (f >= 0 && (unsigned)index < miyako_vm_flag_capacity(bank)) { *value = vm->flags[f][index]; return 0; }
    if (bank == 99 && vm->system_read) return vm->system_read(vm->system_user, (unsigned)index, value);
    return -1;
}

int miyako_vm_set(MiyakoVm *vm, int bank, int index, int32_t value) {
    if (!vm || index < 0) return -1;
    /* 0x41fcb1: index25 jumps directly to the return at0x41fe01.
       This is a proven write-only no-op, NOT storage for the readable state. */
    if (bank == 99 && index == 25) return 0;
    if (bank >= 0 && bank < 10 && index < 100) {
        if (value < 0) value = 0;
        if (value > 255) value = 255;
        vm->variables[bank * 100 + index] = (uint8_t)value; return 0;
    }
    if (bank >= 200 && bank < 210 && index < 97) {
        uint8_t *p = vm->variables + (bank - 200) * 100 + index;
        uint32_t bits = (uint32_t)value;
        for (int i = 3; i >= 0; --i) { p[i] = (uint8_t)bits; bits >>= 8; }
        return 0;
    }
    int f = flag_bank(bank);
    if (f >= 0 && (unsigned)index < miyako_vm_flag_capacity(bank)) {
        uint8_t previous = vm->flags[f][index];
        vm->flags[f][index] = (uint8_t)value;
        /* The writer serializes the new byte. Roll back if durable storage fails. */
        if (bank == 100 && (!vm->system_write || vm->system_write(vm->system_user,
            0x10000u + (unsigned)index, (uint8_t)value))) {
            vm->flags[f][index] = previous; return -1;
        }
        return 0;
    }
    if (bank == 99 && vm->system_write) return vm->system_write(vm->system_user, (unsigned)index, value);
    return -1;
}

int miyako_vm_init(MiyakoVm *vm, const uint8_t *data, size_t size) {
    if (!vm) return -1;
    memset(vm, 0, sizeof(*vm));
    if (miyako_mes_open(&vm->mes, data, size)) return -2;
    uint32_t counts[256];
    if (miyako_mes_validate(&vm->mes, counts)) return -3;
    vm->position = 2;
    vm->last_opcode = -1;
    return 0;
}

static int find_label(const MiyakoVm *vm, const uint8_t *name, size_t length, size_t *target) {
    if (!vm || !name || !length || !target) return -1;
    size_t found = 0;
    for (size_t p = 2; p < vm->mes.code_size;) {
        MiyakoInstruction row;
        int result = miyako_mes_instruction(&vm->mes, p, &row);
        if (result < 0) return -2;
        if (!result) break;
        if (row.op == 0x36 && row.text_size == length && !memcmp(row.text, name, length)) {
            if (found) return -3; /* ambiguous targets are rejected */
            found = p + row.size;
        }
        p += row.size;
    }
    if (!found) return -4;
    *target = found;
    return 0;
}

int miyako_vm_jump(MiyakoVm *vm, const uint8_t *name, size_t length) {
    size_t target;
    int result = find_label(vm, name, length, &target);
    if (result) return result;
    vm->position = target;
    return 0;
}

int miyako_vm_consume(MiyakoVm *vm, unsigned expected_opcode, MiyakoInstruction *row) {
    if (!vm || !row || miyako_mes_instruction(&vm->mes, vm->position, row) != 1 ||
        row->op != expected_opcode) return -1;
    vm->position += row->size;
    return 0;
}

int miyako_vm_choose(MiyakoVm *vm, unsigned index) {
    if (!vm || vm->error || !vm->choice_waiting || index >= vm->choice_count) return -1;
    MiyakoChoice *choice = &vm->choices[index];
    size_t target;
    if (find_label(vm, choice->label, choice->label_size, &target)) return -2;
    vm->position = target;
    vm->choice_waiting = vm->choice_building = 0;
    vm->last_opcode = 9;
    return 0;
}

static int skip_block(MiyakoVm *vm, int level) {
    while (vm->position < vm->mes.code_size) {
        MiyakoInstruction row;
        int result = miyako_mes_instruction(&vm->mes, vm->position, &row);
        if (result <= 0) return -1;
        vm->position += row.size;
        if (row.op == 0x1e && (row.values[0] >> 8) == (unsigned)level) return 0;
    }
    return -1;
}

static int shifted_text(uint8_t *out, size_t capacity, const MiyakoInstruction *row, size_t *length) {
    if (row->text_size >= capacity) return -1;
    for (size_t i = 0; i < row->text_size; ++i) out[i] = row->text[i] + 0x20;
    out[row->text_size] = 0;
    *length = row->text_size;
    return 0;
}

int miyako_vm_run(MiyakoVm *vm, unsigned budget) {
    if (!vm || vm->error) return vm ? vm->error : -1;
    if (vm->timed_waiting) return MIYAKO_VM_TIMED;
    if (vm->interaction_waiting) return MIYAKO_VM_INTERACTION;
    if (vm->movie_waiting) return MIYAKO_VM_MOVIE;
    if (vm->choice_waiting) return MIYAKO_VM_CHOICE;
    for (unsigned n = 0; n < budget; ++n) {
        MiyakoInstruction row;
        int parsed = miyako_mes_instruction(&vm->mes, vm->position, &row);
        if (parsed < 0) return fail(vm, -10, NULL);
        if (!parsed) return vm->choice_building ? fail(vm, -21, NULL) : MIYAKO_VM_END;
        vm->position += row.size;
        ++vm->executed;
        int a = (int16_t)row.values[0], b = (int16_t)row.values[1];
        int c = (int16_t)row.values[2], d = (int16_t)row.values[3];
        int32_t lhs = 0, rhs = 0;
        switch (row.op) {
        case 0x02: /* operand token; original dispatch default */
        case 0x36: /* named label; original dispatch default */
            break;
        case 0x03:
            if (vm->message_count>=1000) return fail(vm,-137,&row);
            vm->message_history[vm->message_count]=(uint16_t)(row.values[0] |
                (vm->message_history[vm->message_count]==0x8000 ? 0x8000 : 0));
            ++vm->message_count;
            if (vm->message_count>999) {
                memmove(vm->message_history,vm->message_history+1,999*sizeof(uint16_t));
                --vm->message_count;
            }
            vm->message_id=row.values[0];break;
        case 0x04:
            vm->message_id = row.values[0]; break;
        case 0x0f:
            /* Native0x429610 clears exactly the1000 ordinary variable bytes. */
            memset(vm->variables, 0, sizeof(vm->variables)); break;
        case 0x1e:
            if (!row.arg && skip_block(vm, row.values[0] >> 8)) return fail(vm, -11, &row);
            break;
        case 0x3b:
            if (miyako_vm_jump(vm, row.text, row.text_size)) return fail(vm, -12, &row);
            break;
        case 0x08:
            /* This corpus uses mode 1 exclusively. Other UI modes stay unsupported. */
            if (vm->choice_building || row.values[0] != 1) return fail(vm, -21, &row);
            vm->choice_count = 0;
            vm->choice_building = 1;
            break;
        case 0x45: {
            if (!vm->choice_building || vm->choice_count >= MIYAKO_MAX_CHOICES ||
                !row.text_size || row.text_size >= sizeof(vm->choices[0].label))
                return fail(vm, -21, &row);
            MiyakoInstruction text;
            if (miyako_vm_consume(vm, 0x4e, &text)) return fail(vm, -22, &row);
            MiyakoChoice *choice = &vm->choices[vm->choice_count];
            if (shifted_text(choice->text, sizeof(choice->text), &text, &choice->text_size))
                return fail(vm, -17, &row);
            memcpy(choice->label, row.text, row.text_size);
            choice->label[row.text_size] = 0;
            choice->label_size = row.text_size;
            choice->position = row.position;
            ++vm->choice_count;
            break;
        }
        case 0x09:
            if (!vm->choice_building || !vm->choice_count || row.values[0]) return fail(vm, -21, &row);
            if (vm->skip_cancel) vm->skip_cancel(vm->skip_user);
            vm->choice_waiting = 1;
            vm->last_opcode = row.op;
            return MIYAKO_VM_CHOICE;
        case 0x5d:
            if (d == 0) lhs = c;
            else {
                if (d != 1 && d != 2) return fail(vm, -13, &row);
                if (miyako_vm_get(vm, a, b, &lhs)) return fail(vm, -14, &row);
                /* Define arithmetic wrap without C signed-overflow UB. */
                lhs = (int32_t)((uint32_t)lhs + (d == 1 ? (uint32_t)c : 0u - (uint32_t)c));
            }
            if (miyako_vm_set(vm, a, b, lhs)) return fail(vm, -14, &row);
            break;
        case 0x5e:
            if (miyako_vm_get(vm, c, d, &lhs) || miyako_vm_set(vm, a, b, lhs)) return fail(vm, -14, &row);
            break;
        case 0x5f:
            if (miyako_vm_get(vm, a, b, &lhs) || miyako_vm_get(vm, c, d, &rhs) ||
                miyako_vm_set(vm, a, b, (int32_t)((uint32_t)lhs + (uint32_t)rhs))) return fail(vm, -14, &row);
            break;
        case 0x60: {
            if (miyako_vm_get(vm, a, b, &lhs)) return fail(vm, -14, &row);
            rhs = c;
            if (d & 0x80) {
                if (miyako_vm_get(vm, ((unsigned)c >> 8) & 255, c & 255, &rhs)) return fail(vm, -14, &row);
                d &= 0x7f;
            }
            int matches;
            switch (d) {
            case 0: matches = lhs == rhs; break; case 1: matches = lhs != rhs; break;
            case 2: matches = lhs > rhs; break; case 3: matches = lhs < rhs; break;
            case 4: matches = lhs >= rhs; break; case 5: matches = lhs <= rhs; break;
            default: return fail(vm, -15, &row);
            }
            MiyakoInstruction token;
            if (miyako_vm_consume(vm, 2, &token))
                return fail(vm, -16, &row);
            if (!matches && skip_block(vm, (int8_t)token.arg)) return fail(vm, -11, &row);
            break;
        }
        case 0x4c:
            if (shifted_text(vm->name, sizeof(vm->name), &row, &vm->name_size)) return fail(vm, -17, &row);
            break;
        case 0x4d:
            if (vm->last_opcode != 0x4c) { vm->name[0] = 0; vm->name_size = 0; }
            if (shifted_text(vm->body, sizeof(vm->body), &row, &vm->body_size)) return fail(vm, -17, &row);
            vm->last_opcode = row.op;
            return MIYAKO_VM_TEXT;
        case 0x07:
            /* Native dispatcher polls skip here only after a body command. */
            if (vm->last_opcode==0x4d && vm->skip_poll) {
                int skip=vm->skip_poll(vm->skip_user);
                if (skip<0) return fail(vm,skip,&row);
                if (skip) break;
            }
            vm->last_opcode = row.op;
            return MIYAKO_VM_CLICK;
        default: {
            if (!vm->event) return fail(vm, -20, &row);
            int state = vm->event(vm->user, &row);
            if (state < 0) return fail(vm, state, &row);
            if (state > 0) { vm->last_opcode = row.op; return state; }
            break;
        }
        }
        vm->last_opcode = row.op;
    }
    return MIYAKO_VM_BUDGET;
}
