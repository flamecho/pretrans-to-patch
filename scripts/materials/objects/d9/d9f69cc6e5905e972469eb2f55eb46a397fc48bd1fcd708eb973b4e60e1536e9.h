#ifndef MIYAKO_SETTINGS_H
#define MIYAKO_SETTINGS_H
#include "miyako_vm.h"

enum { MIYAKO_SETTING_COUNT = 17, MIYAKO_SETTINGS_PAYLOAD = 2088,
       MIYAKO_SETTINGS_BYTES = 32 + MIYAKO_SETTINGS_PAYLOAD };
/* Read: 0=found, 1=absent, negative=I/O failure; exact size is mandatory.
   Write must flush/close before returning success. The inactive slot is used. */
typedef int (*MiyakoSettingsRead)(void *user, unsigned slot, uint8_t *data, size_t size);
typedef int (*MiyakoSettingsWrite)(void *user, unsigned slot, const uint8_t *data, size_t size);
/* Native bank99/7 has an immediate music-volume side effect. It is required. */
typedef int (*MiyakoSettingsEffect)(void *user, unsigned index, int32_t value);
typedef struct {
    MiyakoVm *vm;
    int32_t values[MIYAKO_SETTING_COUNT];
    uint32_t resource_id;
    uint64_t generation;
    int active_slot, loaded, recovered;
    MiyakoSettingsRead read;
    MiyakoSettingsWrite write;
    MiyakoSettingsEffect effect;
    void *io_user, *effect_user;
} MiyakoSettings;

uint32_t miyako_settings_crc(const uint8_t *data, size_t size);
/* Native 0x42d510 volume in hundredths of a decibel, with explicit parameters. */
int miyako_settings_volume_db(int32_t level, int32_t attenuation, int32_t adjustment);
/* Binds callbacks; new state uses proven numeric defaults, not PC player saves.
   Returns 0 for existing state, 1 for first use. Invalid existing slots fail. */
int miyako_settings_open(MiyakoSettings *settings, MiyakoVm *vm, uint32_t resource_id,
                         MiyakoSettingsRead read, MiyakoSettingsWrite write, void *io_user,
                         MiyakoSettingsEffect effect, void *effect_user);
int miyako_settings_flush(MiyakoSettings *settings);
int miyako_settings_get(void *user, unsigned index, int32_t *value);
int miyako_settings_set(void *user, unsigned index, int32_t value);
#endif
