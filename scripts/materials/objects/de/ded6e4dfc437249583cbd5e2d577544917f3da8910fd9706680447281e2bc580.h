#ifndef MIYAKO_VM_H
#define MIYAKO_VM_H
#include "miyako_formats.h"

enum { MIYAKO_VM_BUDGET = 1, MIYAKO_VM_TEXT = 2, MIYAKO_VM_CLICK = 3,
       MIYAKO_VM_END = 4, MIYAKO_VM_CHOICE = 5, MIYAKO_VM_PRESENT = 6,
       MIYAKO_VM_TIMED = 7, MIYAKO_VM_INTERACTION = 8, MIYAKO_VM_MOVIE = 9 };
enum { MIYAKO_MAX_CHOICES = 32 };
typedef struct {
    uint8_t label[64], text[512];
    size_t label_size, text_size, position;
} MiyakoChoice;
/* Return 0 for success, a positive VM yield state, or a negative error. */
typedef int (*MiyakoVmEvent)(void *user, const MiyakoInstruction *row);
typedef int (*MiyakoVmSystemRead)(void *user, unsigned index, int32_t *value);
typedef int (*MiyakoVmSystemWrite)(void *user, unsigned index, int32_t value);
typedef int (*MiyakoVmSkipPoll)(void *user);
typedef void (*MiyakoVmSkipCancel)(void *user);

typedef struct {
    MiyakoMes mes;
    size_t position, error_position;
    int error, error_opcode, last_opcode;
    uint32_t message_id, executed;
    /* Native0x919b90/0x919b98:0x03 appends,0x04 only changes message_id. */
    unsigned message_count;
    uint16_t message_history[1000];
    uint8_t variables[1000];
    /* Native bank sizes differ: 90/98=1024, 95=256, 97=640, 100=100. */
    uint8_t flags[5][1024];
    uint8_t name[512], body[4096];
    size_t name_size, body_size;
    MiyakoChoice choices[MIYAKO_MAX_CHOICES];
    unsigned choice_count;
    int choice_building, choice_waiting;
    int timed_waiting;
    int interaction_waiting;
    int movie_waiting;
    MiyakoVmEvent event;
    MiyakoVmSystemRead system_read;
    MiyakoVmSystemWrite system_write;
    MiyakoVmSkipPoll skip_poll;
    MiyakoVmSkipCancel skip_cancel;
    void *skip_user;
    void *system_user;
    void *user;
} MiyakoVm;

int miyako_vm_init(MiyakoVm *vm, const uint8_t *data, size_t size);
int miyako_vm_get(MiyakoVm *vm, int bank, int index, int32_t *value);
int miyako_vm_set(MiyakoVm *vm, int bank, int index, int32_t value);
unsigned miyako_vm_flag_capacity(int bank);
/* All unsupported effects stop with the exact opcode/offset; nothing is silently skipped. */
int miyako_vm_run(MiyakoVm *vm, unsigned instruction_budget);
int miyako_vm_jump(MiyakoVm *vm, const uint8_t *name, size_t length);
/* Paired operands are consumed exactly once; failure leaves position unchanged. */
int miyako_vm_consume(MiyakoVm *vm, unsigned expected_opcode, MiyakoInstruction *row);
/* Zero-based index; invalid input never advances the script or clears the wait. */
int miyako_vm_choose(MiyakoVm *vm, unsigned index);
#endif
