#ifndef MIYAKO_PREPARED_TRANSPORT_R83_H
#define MIYAKO_PREPARED_TRANSPORT_R83_H
#include "miyako_prepared_audio_r79.h"

enum {
    MIYAKO_TRANSPORT_INVALID_R83 = -500,
    MIYAKO_TRANSPORT_BUSY_R83 = -501,
    MIYAKO_TRANSPORT_PORT_R83 = -502,
    MIYAKO_TRANSPORT_VOLUME_R83 = -503,
    MIYAKO_TRANSPORT_THREAD_R83 = -504,
    MIYAKO_TRANSPORT_START_R83 = -505,
    MIYAKO_TRANSPORT_WAIT_R83 = -506,
    MIYAKO_TRANSPORT_DELETE_R83 = -507,
    MIYAKO_TRANSPORT_DRAIN_R83 = -508,
    MIYAKO_TRANSPORT_RELEASE_R83 = -509,
    MIYAKO_TRANSPORT_OUTPUT_R83 = -510,
    MIYAKO_TRANSPORT_READ_R83 = -511
};

typedef struct MiyakoPreparedTransportR83 MiyakoPreparedTransportR83;

/* Transfer a prepared r79 owner into one SDK channel. On success *audio is
 * cleared and this object owns it until stop completes. On setup failure the
 * caller's pointer remains unchanged. The worker owns port/output while
 * running; the main side only joins, retries release, deletes the thread and
 * disposes the prepared owner after worker access has ended. A natural EOF
 * releases the port but leaves the joined owner for explicit stop. */
int miyako_prepared_transport_start_r83(MiyakoPreparedAudioR79 **audio,
    int gain, MiyakoPreparedTransportR83 **output);
int miyako_prepared_transport_stop_r83(MiyakoPreparedTransportR83 **transport);
int miyako_prepared_transport_status_r83(const MiyakoPreparedTransportR83 *transport);
#endif
