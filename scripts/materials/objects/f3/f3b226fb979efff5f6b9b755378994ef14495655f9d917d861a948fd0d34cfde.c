#include "miyako_display.h"
#include <limits.h>
#include <string.h>

void miyako_display_init(MiyakoDisplay *display, MiyakoVm *vm) {
    memset(display, 0, sizeof(*display));
    display->vm = vm;
    display->next_condition = -1;
}

int miyako_display_visible(MiyakoVm *vm, int32_t condition) {
    if (condition == -1) return 1;
    if (condition < 0 || condition > 65535) return -1;
    int32_t value;
    int bank = (condition >> 8) & 127;
    if (miyako_vm_get(vm, bank, condition & 255, &value)) return -1;
    return (condition & 0x8000) ? value == 0 : value != 0;
}

int miyako_display_event(void *user, const MiyakoInstruction *row) {
    MiyakoDisplay *display = user;
    if (!display || !display->vm || !row) return -30;
    int32_t a = (int16_t)row->values[0], b = (int16_t)row->values[1];
    int32_t c = (int16_t)row->values[2], d = (int16_t)row->values[3];
    unsigned current = display->active_list;
    switch (row->op) {
    case 0x21: {
        unsigned mode = row->arg;
        if (mode == 255) {
            display->active_list = 1;
            display->counts[1] = 0;
            return 0;
        }
        if (mode > 9) return -31;
        if (mode >= 1 && mode <= MIYAKO_TEMPLATE_COUNT) {
            static const unsigned limits[MIYAKO_TEMPLATE_COUNT] = {10,5,30,10,5,30,30};
            unsigned count = display->counts[0];
            if (count > limits[mode - 1]) count = limits[mode - 1];
            memcpy(display->templates[mode - 1], display->lists[0], count * sizeof(MiyakoDisplayItem));
            display->template_counts[mode - 1] = count;
        }
        display->counts[0] = 0;
        display->active_list = 0;
        display->pending_composition = mode == 0;
        return 0;
    }
    case 0x25:
        /* Unlike message IDs, this is bank-byte then index-byte. */
        display->next_condition = ((unsigned)row->arg << 8) | (row->values[0] >> 8);
        return 0;
    case 0x62:
        if (c) {
            int64_t x = (int64_t)display->origin_x + a, y = (int64_t)display->origin_y + b;
            if (x < INT32_MIN || x > INT32_MAX || y < INT32_MIN || y > INT32_MAX) return -34;
            display->origin_x = (int32_t)x; display->origin_y = (int32_t)y;
        }
        else { display->origin_x = a; display->origin_y = b; }
        return 0;
    case 0x54: case 0x61: {
        /* Refuse overflow rather than silently discard effects beyond a capacity. */
        if (display->counts[current] >= MIYAKO_DISPLAY_LIMIT) return -32;
        MiyakoInstruction operand;
        if (miyako_vm_consume(display->vm, row->op == 0x54 ? 0x53 : 0x4e, &operand)) return -33;
        MiyakoDisplayItem item;
        memset(&item, 0, sizeof(item));
        item.condition = display->next_condition;
        if (row->op == 0x61) {
            /* Text metadata uses absolute coordinates, independently of origin 0x62. */
            item.x = a; item.y = b; item.flags = 0x14;
            item.width = c; item.height = d;
            item.text_position = operand.position;
            item.text_mes = display->vm->mes;
        } else {
            int32_t end_x = (int16_t)operand.values[0], end_y = (int16_t)operand.values[1];
            int64_t x = (int64_t)a + display->origin_x, y = (int64_t)b + display->origin_y;
            if (x < INT32_MIN || x > INT32_MAX || y < INT32_MIN || y > INT32_MAX) return -34;
            item.x = (int32_t)x; item.y = (int32_t)y;
            item.flags = (int16_t)operand.values[2];
            if (item.flags & 0x40) {
                item.source_x = c; item.source_y = d;
                item.width = end_x; item.height = end_y;
            } else {
                x -= c; y -= d;
                if (x < INT32_MIN || x > INT32_MAX || y < INT32_MIN || y > INT32_MAX) return -34;
                item.source_x = (int32_t)x; item.source_y = (int32_t)y;
                item.width = end_x - c; item.height = end_y - d;
            }
        }
        display->lists[current][display->counts[current]++] = item;
        display->next_condition = -1;
        if (row->op == 0x54) display->pending_composition = 1;
        return 0;
    }
    default:
        return -20;
    }
}
