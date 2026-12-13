#ifndef JN_PATCH_CORE_H
#define JN_PATCH_CORE_H
#include <windows.h>
#include <stdint.h>

#define JN_PATH 32768
typedef void (*patch_notify)(void *context, int percent, const wchar_t *status,
                             const wchar_t *log);
typedef struct {
    const wchar_t *source;
    const wchar_t *target;
    const unsigned char *delta;
    uint64_t delta_size;
    HANDLE cancel_event;
    patch_notify notify;
    void *context;
} patch_job;

/* 0 = verified success, 1 = failure, 2 = user cancellation.
   No existing file is overwritten. Failed partial files are retained. */
int patch_run(const patch_job *job);
#endif
