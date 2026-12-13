#ifndef MIYAKO_UI_H
#define MIYAKO_UI_H
#include "miyako_vm.h"

enum { MIYAKO_BUTTON_LIMIT = 100, MIYAKO_BUTTON_PARTS = 16, MIYAKO_BUTTON_TEMPLATES = 4 };
typedef struct {
    int32_t mode, unused, x, y, style, reserved, origin_x, origin_y, width, height;
    size_t text_position;
    MiyakoMes text_mes;
} MiyakoButtonPart;
typedef struct {
    int32_t kind, condition, left, top, right, bottom;
    int32_t directions[4], confirm_sound, hover_sound;
    char label[32];
    MiyakoButtonPart parts[MIYAKO_BUTTON_PARTS];
    unsigned part_count;
} MiyakoButton;
typedef struct {
    MiyakoVm *vm;
    MiyakoButton buttons[MIYAKO_BUTTON_LIMIT];
    unsigned count;
    int current;
    MiyakoButton templates[MIYAKO_BUTTON_TEMPLATES][10];
    unsigned template_counts[MIYAKO_BUTTON_TEMPLATES];
    int32_t next_condition;
    unsigned next_style_flag;
    int navigation;
} MiyakoUi;

void miyako_ui_init(MiyakoUi *ui, MiyakoVm *vm);
/* Construction/capture only; input dispatch and button effects remain separate. */
int miyako_ui_event(MiyakoUi *ui, const MiyakoInstruction *row);
#endif
