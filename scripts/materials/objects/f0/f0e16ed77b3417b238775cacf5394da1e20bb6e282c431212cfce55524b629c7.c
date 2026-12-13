#include "miyako_settings.h"
#include <string.h>

/* 0x41f800/0x41fae0 -> 0x4cac40 config; defaults from 0x453da0.
   Names, playback status, input state and unknown bank99 values are separate. */
static const unsigned indexes[MIYAKO_SETTING_COUNT] = {
    5,6,7,8,9,10,11,12,13,14,15,16,17,18,20,240,241
};
static const int32_t defaults[MIYAKO_SETTING_COUNT] = {
    1,1,25,25,29,1,10,1,0,1,1,8,0,1,1,0,0
};
static const unsigned banks[] = {95,97,98,100};
static const unsigned rows[] = {1,2,3,4};
static const uint8_t magic[8] = {'M','Y','S','K','S','E','T',0};

uint32_t miyako_settings_crc(const uint8_t *data, size_t size) {
    uint32_t crc = UINT32_MAX;
    for (size_t i = 0; i < size; ++i) {
        crc ^= data[i];
        for (unsigned j = 0; j < 8; ++j) crc = (crc >> 1) ^ (0xedb88320u & (0u - (crc & 1u)));
    }
    return ~crc;
}
int miyako_settings_volume_db(int32_t level, int32_t attenuation, int32_t adjustment) {
    int64_t volume = (int64_t)level * 2 - attenuation;
    if (volume < 1) return -10000;
    volume = ((volume - 60) * 100) / 2 + adjustment;
    if (volume > 0) volume = 0;
    if (volume < -3000) volume = -3000;
    return (int)volume;
}
static uint32_t read32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
static void write32(uint8_t *p, uint32_t value) {
    for (unsigned i = 0; i < 4; ++i) { p[i] = (uint8_t)value; value >>= 8; }
}
static uint64_t read64(const uint8_t *p) { return read32(p) | ((uint64_t)read32(p + 4) << 32); }
static void write64(uint8_t *p, uint64_t value) { write32(p, (uint32_t)value); write32(p + 4, (uint32_t)(value >> 32)); }
static int setting_index(unsigned index) {
    for (int i = 0; i < MIYAKO_SETTING_COUNT; ++i) if (indexes[i] == index) return i;
    return -1;
}
static int valid(const uint8_t *data, uint32_t resource_id) {
    if (memcmp(data, magic, 8) || read32(data + 8) != 1 ||
        read32(data + 12) != MIYAKO_SETTINGS_PAYLOAD || read32(data + 16) != resource_id ||
        !read64(data + 20)) return 0;
    uint32_t expected = read32(data + 28);
    /* Include the generation and identity in the checksum as well as payload. */
    uint8_t copy[MIYAKO_SETTINGS_BYTES];
    memcpy(copy, data, sizeof(copy)); memset(copy + 28, 0, 4);
    return expected == miyako_settings_crc(copy, sizeof(copy));
}
static void payload(MiyakoSettings *settings, uint8_t *data, int load) {
    for (unsigned i = 0; i < MIYAKO_SETTING_COUNT; ++i) {
        if (load) settings->values[i] = (int32_t)read32(data + 4 * i);
        else write32(data + 4 * i, (uint32_t)settings->values[i]);
    }
    size_t offset = 4 * MIYAKO_SETTING_COUNT;
    for (unsigned i = 0; i < 4; ++i) {
        size_t size = miyako_vm_flag_capacity((int)banks[i]);
        if (load) memcpy(settings->vm->flags[rows[i]], data + offset, size);
        else memcpy(data + offset, settings->vm->flags[rows[i]], size);
        offset += size;
    }
}

int miyako_settings_open(MiyakoSettings *settings, MiyakoVm *vm, uint32_t resource_id,
                         MiyakoSettingsRead read, MiyakoSettingsWrite write, void *io_user,
                         MiyakoSettingsEffect effect, void *effect_user) {
    if (!settings || !vm || !read || !write) return -60;
    settings->loaded = 0;
    vm->system_user = NULL; vm->system_read = NULL; vm->system_write = NULL;
    uint8_t slots[2][MIYAKO_SETTINGS_BYTES];
    int status[2], usable[2];
    for (unsigned i = 0; i < 2; ++i) {
        status[i] = read(io_user, i, slots[i], sizeof(slots[i]));
        usable[i] = !status[i] && valid(slots[i], resource_id);
    }
    if (!usable[0] && !usable[1] && (status[0] != 1 || status[1] != 1)) return -61;
    if (usable[0] && usable[1] && read64(slots[0] + 20) == read64(slots[1] + 20) &&
        memcmp(slots[0], slots[1], sizeof(slots[0]))) return -62;
    memset(settings, 0, sizeof(*settings));
    settings->vm = vm; settings->resource_id = resource_id; settings->active_slot = -1;
    settings->read = read; settings->write = write; settings->io_user = io_user;
    settings->effect = effect; settings->effect_user = effect_user;
    memcpy(settings->values, defaults, sizeof(defaults));
    /* 0x405f90 fresh-state path writes bank100/85=5, before START executes. */
    for (unsigned i = 0; i < 4; ++i) memset(vm->flags[rows[i]], 0, miyako_vm_flag_capacity((int)banks[i]));
    vm->flags[4][85] = 5;
    if (usable[0] || usable[1]) {
        unsigned slot = usable[1] && (!usable[0] || read64(slots[1] + 20) > read64(slots[0] + 20)) ? 1 : 0;
        settings->active_slot = (int)slot; settings->generation = read64(slots[slot] + 20);
        settings->recovered = (!usable[1 - slot] && status[1 - slot] != 1);
        payload(settings, slots[slot] + 32, 1);
    }
    int32_t music = settings->values[setting_index(7)];
    if (!effect || effect(effect_user, 7, music)) return -63;
    settings->loaded = 1;
    vm->system_user = settings; vm->system_read = miyako_settings_get; vm->system_write = miyako_settings_set;
    int fresh = settings->active_slot < 0;
    if (fresh) {
        int result = miyako_settings_flush(settings);
        if (result) {
            settings->loaded = 0;
            vm->system_user = NULL; vm->system_read = NULL; vm->system_write = NULL;
            return result;
        }
    }
    return fresh ? 1 : 0;
}

int miyako_settings_flush(MiyakoSettings *settings) {
    if (!settings || !settings->loaded || !settings->vm || !settings->write ||
        settings->generation == UINT64_MAX) return -64;
    uint8_t data[MIYAKO_SETTINGS_BYTES] = {0};
    memcpy(data, magic, 8); write32(data + 8, 1); write32(data + 12, MIYAKO_SETTINGS_PAYLOAD);
    write32(data + 16, settings->resource_id); write64(data + 20, settings->generation + 1);
    payload(settings, data + 32, 0); write32(data + 28, miyako_settings_crc(data, sizeof(data)));
    unsigned slot = settings->active_slot == 0 ? 1 : 0;
    if (settings->write(settings->io_user, slot, data, sizeof(data))) return -65;
    /* Read back before committing; a short/corrupt write keeps the active slot. */
    uint8_t reread[MIYAKO_SETTINGS_BYTES];
    if (settings->read(settings->io_user, slot, reread, sizeof(reread)) ||
        memcmp(data, reread, sizeof(data))) return -66;
    settings->active_slot = (int)slot; ++settings->generation;
    return 0;
}

int miyako_settings_get(void *user, unsigned index, int32_t *value) {
    MiyakoSettings *settings = user;
    if (!settings || !settings->loaded || !value) return -60;
    int i = setting_index(index);
    if (i < 0) return -67;
    *value = settings->values[i]; return 0;
}

int miyako_settings_set(void *user, unsigned index, int32_t value) {
    MiyakoSettings *settings = user;
    if (!settings || !settings->loaded) return -60;
    if (index >= 0x10000u && index < 0x10000u + 100) return miyako_settings_flush(settings);
    int i = setting_index(index);
    /* Index14 starts/stops live audio in the original; do not pretend to support it. */
    if (i < 0 || index == 14) return -67;
    if (index == 7 && (!settings->effect || settings->effect(settings->effect_user, index, value))) return -63;
    settings->values[i] = value; return 0;
}
