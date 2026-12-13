#include "miyako_ui.h"
#include <string.h>

void miyako_ui_init(MiyakoUi *ui, MiyakoVm *vm) {
    memset(ui, 0, sizeof(*ui)); ui->vm = vm; ui->current = -1; ui->next_condition = -1;
}

int miyako_ui_event(MiyakoUi *ui, const MiyakoInstruction *row) {
    if (!ui || !ui->vm || !row) return -60;
    int a = (int16_t)row->values[0], b = (int16_t)row->values[1];
    int c = (int16_t)row->values[2], d = (int16_t)row->values[3];
    if (row->op < 0x29) { a = row->arg; b = row->values[0] >> 8; }
    MiyakoButton *button = ui->current >= 0 && (unsigned)ui->current < ui->count ? &ui->buttons[ui->current] : NULL;
    switch (row->op) {
    case 0x17: {
        if (a < 0 || a > 4 || b) return -61;
        if (a) {
            static const unsigned limits[MIYAKO_BUTTON_TEMPLATES] = {9,4,10,9};
            unsigned count = ui->count;
            if (count > limits[a - 1]) count = limits[a - 1];
            if (a == 1 || a == 4) {
                for (unsigned i = 0; i < count; ++i) ui->buttons[i].kind = 1;
            } else if (a == 3 && count) ui->buttons[0].kind = 0x83;
            memcpy(ui->templates[a - 1], ui->buttons, count * sizeof(*button));
            ui->template_counts[a - 1] = count;
        }
        ui->count = 0; ui->current = -1; ui->navigation = 0;
        return 0;
    }
    case 0x50: {
        if (ui->count >= MIYAKO_BUTTON_LIMIT) return -62;
        MiyakoInstruction label;
        size_t position = ui->vm->position;
        if (miyako_mes_instruction(&ui->vm->mes, position, &label) != 1 ||
            (label.op != 0x3b && label.op != 2)) return -63;
        if (label.op == 0x3b && label.text_size >= sizeof(ui->buttons[0].label)) return -64;
        ui->vm->position += label.size;
        button = &ui->buttons[ui->count]; memset(button, 0, sizeof(*button));
        button->left = a; button->top = b; button->right = c; button->bottom = d;
        button->condition = ui->next_condition;
        button->confirm_sound = button->hover_sound = 255;
        if (label.op == 2) button->kind = (int8_t)label.arg;
        else {
            memcpy(button->label, label.text, label.text_size); button->label[label.text_size] = 0;
            if (label.text_size == 1 && label.text[0] == '*') button->kind = 1;
        }
        ui->current = (int)ui->count++;
        ui->next_condition = -1; ui->next_style_flag = 0;
        return 0;
    }
    case 0x51: {
        MiyakoInstruction operand;
        if (miyako_vm_consume(ui->vm, 0x53, &operand)) return -63;
        if (!button) return -65;
        unsigned mode = operand.values[3];
        /* 14/15 target a separate native global object; require that backend. */
        if (mode == 14 || mode == 15 || mode == 0 || mode > 24) return -66;
        unsigned copies = mode <= 21 ? 1 : mode == 24 ? 4 : 2;
        if (copies > MIYAKO_BUTTON_PARTS - button->part_count) return -67;
        if (mode == 20) button->kind = 4;
        if (mode == 21) button->kind = 12;
        for (unsigned i = 0; i < copies; ++i) {
            MiyakoButtonPart *part = &button->parts[button->part_count++];
            memset(part, 0, sizeof(*part));
            part->mode = i ? 13 : (int32_t)mode;
            part->x = a; part->y = b; part->origin_x = c; part->origin_y = d;
            part->width = (int16_t)operand.values[0]; part->height = (int16_t)operand.values[1];
            part->style = (int16_t)(operand.values[2] | ui->next_style_flag);
        }
        ui->next_style_flag = 0;
        return 0;
    }
    case 0x52: {
        MiyakoInstruction text;
        if (miyako_vm_consume(ui->vm, 0x46, &text)) return -63;
        if (!button) return -65;
        if (button->part_count == MIYAKO_BUTTON_PARTS) return -67;
        if (!d || text.text_size > 4096) return -66;
        MiyakoButtonPart *part = &button->parts[button->part_count++];
        memset(part, 0, sizeof(*part));
        part->mode = d; part->x = a; part->y = b; part->style = c;
        part->width = (int32_t)(text.text_size * 12 + 1); part->height = 25;
        part->text_position = text.position;
        part->text_mes = ui->vm->mes;
        return 0;
    }
    case 0x14:
        if (!button) return -65;
        button->hover_sound = a; button->confirm_sound = b;
        return 0;
    case 0x19:
        ui->next_style_flag = 128;
        return 0;
    case 0x5a:
        if (!button) return -65;
        /* Native offsets 334,338,32c,330, kept in operand order. */
        button->directions[0] = a; button->directions[1] = b;
        button->directions[2] = c; button->directions[3] = d;
        ui->navigation = 1;
        return 0;
    default:
        return -20;
    }
}
