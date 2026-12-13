#ifndef MIYAKO_SKIP_H
#define MIYAKO_SKIP_H
#include "miyako_settings.h"

enum { MIYAKO_READ_COUNT = 1024, MIYAKO_READ_BYTES = 32 + 4 * MIYAKO_READ_COUNT };
/* Native0x9032e8 is a separate1024-int progress table. The port stores it in
   its own alternating/checksummed envelope, not inside the old settings file. */
typedef struct {
    MiyakoVm *vm;
    int32_t progress[MIYAKO_READ_COUNT];
    int32_t state, input_blocked;
    int term, control_held, loaded, dirty, active_slot, recovered;
    uint32_t resource_id;
    uint64_t generation;
    MiyakoSettingsRead read;
    MiyakoSettingsWrite write;
    void *io_user;
} MiyakoSkip;

int miyako_skip_open(MiyakoSkip *skip, MiyakoVm *vm, uint32_t resource_id,
                     MiyakoSettingsRead read, MiyakoSettingsWrite write, void *user);
int miyako_skip_flush(MiyakoSkip *skip);
/*0x41f730/0x41f770: return0/1, or a negative unsupported/storage-state error. */
int miyako_skip_poll(void *user);
void miyako_skip_cancel(void *user);
/* Destination mark is bank98 after marking the outgoing script. */
int miyako_skip_script(MiyakoSkip *skip, int term, int destination_read);
#endif
