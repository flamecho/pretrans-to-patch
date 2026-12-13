#include "miyako_skip.h"
#include <string.h>

static const uint8_t magic[8] = {'M','Y','S','K','R','E','A','D'};
static uint32_t read32(const uint8_t *p) {
    return (uint32_t)p[0] | (uint32_t)p[1]<<8 | (uint32_t)p[2]<<16 | (uint32_t)p[3]<<24;
}
static void write32(uint8_t *p, uint32_t v) {
    for (unsigned i=0;i<4;++i) { p[i]=(uint8_t)v;v>>=8; }
}
static uint64_t read64(const uint8_t *p) { return read32(p) | (uint64_t)read32(p+4)<<32; }
static void write64(uint8_t *p,uint64_t v) { write32(p,(uint32_t)v);write32(p+4,(uint32_t)(v>>32)); }
static int valid(const uint8_t *data,uint32_t identity) {
    if (memcmp(data,magic,8) || read32(data+8)!=1 || read32(data+12)!=4096 ||
        read32(data+16)!=identity || !read64(data+20)) return 0;
    uint8_t copy[MIYAKO_READ_BYTES];
    memcpy(copy,data,sizeof(copy));memset(copy+28,0,4);
    return read32(data+28)==miyako_settings_crc(copy,sizeof(copy));
}
int miyako_skip_flush(MiyakoSkip *skip) {
    if (!skip || !skip->loaded || !skip->read || !skip->write) return -120;
    if (!skip->dirty) return 0;
    if (skip->generation==UINT64_MAX) return -124;
    uint8_t data[MIYAKO_READ_BYTES]={0},reread[MIYAKO_READ_BYTES];
    memcpy(data,magic,8);write32(data+8,1);write32(data+12,4096);
    write32(data+16,skip->resource_id);write64(data+20,skip->generation+1);
    for (unsigned i=0;i<MIYAKO_READ_COUNT;++i) write32(data+32+4*i,(uint32_t)skip->progress[i]);
    write32(data+28,miyako_settings_crc(data,sizeof(data)));
    unsigned slot=skip->active_slot==0 ? 1 : 0;
    if (skip->write(skip->io_user,slot,data,sizeof(data))) return -125;
    if (skip->read(skip->io_user,slot,reread,sizeof(reread)) || memcmp(data,reread,sizeof(data))) return -126;
    skip->active_slot=(int)slot;++skip->generation;skip->dirty=0;
    return 0;
}
int miyako_skip_open(MiyakoSkip *skip,MiyakoVm *vm,uint32_t identity,
                     MiyakoSettingsRead read,MiyakoSettingsWrite write,void *user) {
    if (!skip || !vm || !read || !write || skip->loaded) return -120;
    uint8_t slots[2][MIYAKO_READ_BYTES];
    int status[2],usable[2];
    for (unsigned i=0;i<2;++i) {
        status[i]=read(user,i,slots[i],sizeof(slots[i]));
        usable[i]=!status[i] && valid(slots[i],identity);
    }
    if (!usable[0] && !usable[1] && (status[0]!=1 || status[1]!=1)) return -121;
    if (usable[0] && usable[1] && read64(slots[0]+20)==read64(slots[1]+20) &&
        memcmp(slots[0],slots[1],sizeof(slots[0]))) return -122;
    memset(skip,0,sizeof(*skip));skip->vm=vm;skip->term=-1;skip->active_slot=-1;
    skip->read=read;skip->write=write;skip->io_user=user;skip->resource_id=identity;
    if (usable[0] || usable[1]) {
        unsigned slot=usable[1] && (!usable[0] || read64(slots[1]+20)>read64(slots[0]+20)) ? 1 : 0;
        skip->active_slot=(int)slot;skip->generation=read64(slots[slot]+20);
        skip->recovered=!usable[1-slot] && status[1-slot]!=1;
        for (unsigned i=0;i<MIYAKO_READ_COUNT;++i) skip->progress[i]=(int32_t)read32(slots[slot]+32+4*i);
    }
    skip->loaded=1;
    if (skip->active_slot<0) {
        skip->dirty=1;
        int result=miyako_skip_flush(skip);
        if (result) { skip->loaded=0;return result; }
        return 1;
    }
    return 0;
}
int miyako_skip_script(MiyakoSkip *skip,int term,int destination_read) {
    if (!skip || !skip->loaded || term < -1 || term>=MIYAKO_READ_COUNT) return -123;
    skip->term=term;
    /*0x422cc0 returns bank98 of the destination (zero for an unlisted script).
     0x422d90 resets state when that byte is zero, including mode1 reentry. */
    if (!destination_read) skip->state=0;
    return 0;
}
int miyako_skip_poll(void *user) {
    MiyakoSkip *skip=user;
    if (!skip || !skip->loaded || !skip->vm || skip->term < -1 ||
        skip->term>=MIYAKO_READ_COUNT || skip->vm->message_id>65535) return -123;
    int32_t mode;
    if (miyako_vm_get(skip->vm,99,241,&mode)) return -123;
    int unread=0;
    if (mode==1 && skip->term>=0 && skip->progress[skip->term]<=(int32_t)skip->vm->message_id) {
        int32_t current=(int32_t)skip->vm->message_id;
        if (skip->progress[skip->term]!=current) { skip->progress[skip->term]=current;skip->dirty=1; }
        unread=1;
    }
    /* Equality is intentionally unread, and only state1 is cancelled. */
    if (unread && skip->state==1) { skip->state=0;return 0; }
    return !skip->input_blocked && (skip->control_held || skip->state!=0);
}
void miyako_skip_cancel(void *user) {
    MiyakoSkip *skip=user;
    if (skip && skip->loaded) skip->state=0;
}
