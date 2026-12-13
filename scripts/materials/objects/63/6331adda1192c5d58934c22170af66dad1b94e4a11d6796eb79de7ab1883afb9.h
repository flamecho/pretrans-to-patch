#ifndef MIYAKO_FORWARDER_LAUNCH_H
#define MIYAKO_FORWARDER_LAUNCH_H
#include <stddef.h>
#include <stdint.h>
#define CORKDECK_TITLE_ID UINT64_C(0x0548EABB35576000)
struct corkdeck_game_launch { uint32_t magic; uint32_t version; uint32_t game_id; uint32_t reserved; };
static inline struct corkdeck_game_launch corkdeck_game_launch_make(uint32_t id) { return (struct corkdeck_game_launch){0x47525541,1,id,0}; }
static inline int corkdeck_game_launch_valid(const struct corkdeck_game_launch *launch,size_t size) { return size==sizeof(*launch)&&launch->magic==0x47525541&&launch->version==1&&launch->game_id&&!launch->reserved; }
#endif
