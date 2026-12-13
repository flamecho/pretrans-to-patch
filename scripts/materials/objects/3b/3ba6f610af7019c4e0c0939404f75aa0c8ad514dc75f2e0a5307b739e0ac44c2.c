/* Bounded codec for the native CZ2 indexed texture blocks. */
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API
#endif

typedef struct {
    uint32_t *keys;
    uint32_t *codes;
    size_t capacity;
} dictionary;

static size_t hash(uint32_t v, size_t mask) {
    v ^= v >> 16;
    v *= UINT32_C(0x7feb352d);
    v ^= v >> 15;
    return v & mask;
}

API size_t cz2_encode(const uint8_t *src, size_t size, uint8_t *dst, size_t capacity) {
    if (!size || size > 220000 || capacity < size*3) return 0;
    dictionary d = {0};
    d.capacity=512;
    while (d.capacity < size*2) d.capacity*=2;
    d.keys=calloc(d.capacity,sizeof(*d.keys));
    d.codes=malloc(d.capacity*sizeof(*d.codes));
    if (!d.keys || !d.codes) { free(d.keys); free(d.codes); return 0; }
    uint32_t word=src[0], next=257, bits=0, stream=0;
    size_t out=0;
    for (size_t i=1;i<=size;++i) {
        uint32_t key=(word<<8)|(i<size ? src[i] : 0);
        if(i<size) {
            size_t mask=d.capacity-1, slot=hash(key,mask);
            while(d.keys[slot] && d.keys[slot]!=key+1) slot=(slot+1)&mask;
            if(d.keys[slot]) { word=d.codes[slot]; continue; }
            d.keys[slot]=key+1; d.codes[slot]=next++;
        }
        stream |= ((word<<1)|(word>32767))<<bits;
        bits += word>32767 ? 19 : 16;
        while(bits>=8) { dst[out++]=(uint8_t)stream; stream>>=8; bits-=8; }
        if(i<size) word=src[i];
    }
    if(bits) dst[out++]=(uint8_t)stream;
    free(d.keys); free(d.codes); return out;
}

typedef struct { size_t start; size_t length; uint8_t tail; } run;

API int cz2_decode(const uint8_t *src,size_t packed,uint8_t *dst,size_t expected) {
    if(!expected || packed<2) return 0;
    size_t limit=packed/2+258;
    run *table=malloc(limit*sizeof(*table));
    if(!table)return 0;
    uint32_t stream=0,bits=0;size_t input=0,out=0,next=257,previous=0,prevlen=0;
    int valid=0;
    while(out<expected) {
        while(bits<19 && input<packed){ stream|=(uint32_t)src[input++]<<bits;bits+=8; }
        unsigned need=(stream&1)?19:16;
        if(bits<need) goto end;
        uint32_t code=(stream & ((UINT32_C(1)<<need)-1))>>1;
        bits-=need;stream>>=need;
        size_t begin=out,len=1;
        uint8_t first;
        if(code<256){first=(uint8_t)code;dst[out++]=first;}
        else if(code==next && prevlen && expected-out>prevlen) {
            len=prevlen+1;first=dst[previous];memcpy(dst+out,dst+previous,prevlen);out+=prevlen;dst[out++]=first;
        } else {
            if(code<=256 || code>=next)goto end;
            run e=table[code];len=e.length+1;
            if(len>expected-out)goto end;
            first=dst[e.start];memcpy(dst+out,dst+e.start,e.length);out+=e.length;dst[out++]=e.tail;
        }
        if(prevlen){ if(next>=limit)goto end;table[next++]=(run){previous,prevlen,first}; }
        previous=begin;prevlen=len;
    }
    valid = out==expected && input==packed && bits<8;
end:
    free(table);return valid;
}
