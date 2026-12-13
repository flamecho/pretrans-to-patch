#include "miyako_resample.h"
int miyako_resample_48000(const int16_t *input, size_t frames, unsigned channels,
                          unsigned rate, int16_t *output, size_t capacity,
                          size_t *written) {
    if (!input || !output || !written || !frames || channels<1 || channels>2 ||
        rate<8000 || rate>48000 ||
        frames>SIZE_MAX/(channels*sizeof(int16_t))) return -1;
#if SIZE_MAX > UINT32_MAX
    /* On32-bit Vita every size_t input already fits this64-bit product.
       Keep the necessary host64-bit guard without an always-false warning. */
    if (frames>(UINT64_MAX-47999)/48000) return -1;
#endif
    uint64_t total=((uint64_t)frames*48000+rate-1)/rate;
    if (total>capacity || total>SIZE_MAX/(channels*sizeof(int16_t))) return -1;
    size_t count=(size_t)total;
    for (size_t i=0;i<count;++i) {
        uint64_t phase=(uint64_t)i*rate;
        size_t a=(size_t)(phase/48000), b=a+1<frames ? a+1 : a;
        unsigned fraction=(unsigned)(phase%48000);
        for (unsigned c=0;c<channels;++c) {
            int64_t value=(int64_t)input[a*channels+c]*(48000-fraction)+
                          (int64_t)input[b*channels+c]*fraction;
            output[i*channels+c]=(int16_t)(value/48000);
        }
    }
    *written=count; return 0;
}
