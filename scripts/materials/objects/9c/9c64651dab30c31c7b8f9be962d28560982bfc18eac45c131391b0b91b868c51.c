#define ZSTD_ZBIC_SUPPORT 1
#define ZSTD_DISABLE_ASM 1
#include "zstd.inc"

__declspec(dllexport) size_t decode_bic(void *target, size_t capacity,
                                       const void *source, size_t size) {
    return ZSTD_decompress(target, capacity, source, size);
}

__declspec(dllexport) const char *decode_error(size_t result) {
    return ZSTD_getErrorName(result);
}
