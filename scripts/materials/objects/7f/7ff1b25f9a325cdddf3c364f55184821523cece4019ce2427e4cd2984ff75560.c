#include "miyako_movie_file_guard_r82.h"
#include "miyako_identity_sha256_r52.h"
#include <string.h>

static int overlap(const void *a, size_t an, const void *b, size_t bn)
{
    uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
    if (x>UINTPTR_MAX-an || y>UINTPTR_MAX-bn) return 1;
    return an && bn && x<y+bn && y<x+an;
}
static void hash(const void *bytes, size_t size, uint8_t result[32])
{
    MiyakoIdentitySha256R52 state;
    miyako_identity_sha256_init_r52(&state);
    miyako_identity_sha256_add_r52(&state,bytes,size);
    miyako_identity_sha256_end_r52(&state,result);
}
static int latch(MiyakoMovieFileGuardR82 *guard,int code)
{
    int expected=0;
    __atomic_compare_exchange_n(&guard->fault,&expected,code,0,__ATOMIC_ACQ_REL,__ATOMIC_ACQUIRE);
    return __atomic_load_n(&guard->fault,__ATOMIC_ACQUIRE);
}
static int enter(MiyakoMovieFileGuardR82 *guard)
{
    if (!guard || guard->self!=guard || guard->ready!=1) return MIYAKO_MOVIE_FILE_INVALID_R82;
    unsigned expected=0;
    if (!__atomic_compare_exchange_n(&guard->lock,&expected,1,0,__ATOMIC_ACQUIRE,__ATOMIC_RELAXED)) {
        /* 1=running, 2=cancel before publication, 3=publication committed.
         * A collision after the commit point rejects only the new caller. */
        if (expected!=3) {
            expected=1;
            (void)__atomic_compare_exchange_n(&guard->lock,&expected,2,0,__ATOMIC_ACQ_REL,__ATOMIC_ACQUIRE);
            (void)latch(guard,MIYAKO_MOVIE_FILE_BUSY_R82);
        }
        return MIYAKO_MOVIE_FILE_BUSY_R82;
    }
    return 0;
}
static void leave(MiyakoMovieFileGuardR82 *guard)
{
    __atomic_store_n(&guard->lock,0,__ATOMIC_RELEASE);
}
static int binding_valid(const MiyakoMovieFileGuardR82 *guard)
{
    if (guard->self!=guard || guard->ready!=1) return 0;
    uint8_t actual[32]; hash(&guard->binding,sizeof(guard->binding),actual);
    return !memcmp(actual,guard->binding_sha256,32);
}
static int source_valid(const MiyakoMovieFileBindingR82 *binding)
{
    uint8_t actual[32];
    if (memcmp(binding->source,&binding->snapshot,sizeof(binding->snapshot))) return 0;
    hash(binding->snapshot.catalog.wire,binding->snapshot.catalog.size,actual);
    return !memcmp(actual,binding->snapshot.catalog.catalog_root,32);
}
static int protected_output(const MiyakoMovieFileGuardR82 *guard,
    const MiyakoMovieFileBindingR82 *binding,const void *output,size_t bytes)
{
    return overlap(output,bytes,guard,sizeof(*guard)) ||
        overlap(output,bytes,binding->source,sizeof(*binding->source)) ||
        overlap(output,bytes,binding->snapshot.catalog.wire,binding->snapshot.catalog.size) ||
        overlap(output,bytes,binding->chunk_work,MIYAKO_CHUNK_WORK_R71) ||
        overlap(output,bytes,binding->request_work,binding->request_work_size);
}
static int accepted(const char *filename)
{
    return filename && (!strcmp(filename,"miyako.mp4") ||
        !strcmp(filename,"port_media/movie/miyako.mp4") || !strcmp(filename,"movie/miyako.wmv"));
}
static int open_file(void *object,const char *filename)
{
    MiyakoMovieFileGuardR82 *guard=object;
    int result=enter(guard); if (result) return result;
    if ((result=__atomic_load_n(&guard->fault,__ATOMIC_ACQUIRE))) goto done;
    if (!binding_valid(guard) || !source_valid(&guard->binding)) result=latch(guard,MIYAKO_MOVIE_FILE_DRIFT_R82);
    else if (!accepted(filename) || guard->open) result=latch(guard,MIYAKO_MOVIE_FILE_PATH_R82);
    else guard->open=1;
done:
    leave(guard);return result ? result : 1;
}
static int close_file(void *object)
{
    MiyakoMovieFileGuardR82 *guard=object;
    int result=enter(guard); if (result) return result;
    /* Never dereference a drifted binding to end this logical-only borrow. */
    if (!guard->open) result=MIYAKO_MOVIE_FILE_INVALID_R82;
    else guard->open=0;
    leave(guard);return result;
}
static int read_offset(void *object,uint8_t *buffer,uint64_t position,uint32_t length)
{
    MiyakoMovieFileGuardR82 *guard=object;
    int result=enter(guard); if (result) return result;
    if ((result=__atomic_load_n(&guard->fault,__ATOMIC_ACQUIRE))) goto done;
    if (!binding_valid(guard)) { result=latch(guard,MIYAKO_MOVIE_FILE_DRIFT_R82);goto done; }
    MiyakoMovieFileBindingR82 binding=guard->binding;
    if (!guard->open || !buffer || !length || length>MIYAKO_MOVIE_FILE_MAX_READ_R80 ||
        position>binding.snapshot.member.bytes || length>binding.snapshot.member.bytes-position ||
        protected_output(guard,&binding,buffer,length)) {
        result=latch(guard,MIYAKO_MOVIE_FILE_INVALID_R82);goto done;
    }
    if (!source_valid(&binding)) { result=latch(guard,MIYAKO_MOVIE_FILE_DRIFT_R82);goto done; }
    size_t got=0;
    result=miyako_chunk_read_at_r71(binding.source,position,binding.request_work,length,&got,
        binding.chunk_work,MIYAKO_CHUNK_WORK_R71);
    if (result) { result=latch(guard,result);goto done; }
    if (got!=length) { result=latch(guard,MIYAKO_MOVIE_FILE_READ_R82);goto done; }
    if (!binding_valid(guard) || memcmp(&binding,&guard->binding,sizeof(binding)) || !source_valid(&binding)) {
        result=latch(guard,MIYAKO_MOVIE_FILE_DRIFT_R82);goto done;
    }
    result=__atomic_load_n(&guard->fault,__ATOMIC_ACQUIRE);
    if (!result) {
        unsigned expected=1;
        if (!__atomic_compare_exchange_n(&guard->lock,&expected,3,0,__ATOMIC_ACQ_REL,__ATOMIC_ACQUIRE))
            result=latch(guard,MIYAKO_MOVIE_FILE_BUSY_R82);
        else memcpy(buffer,binding.request_work,length);
    }
done:
    leave(guard);return result;
}
static uint64_t size_file(void *object)
{
    MiyakoMovieFileGuardR82 *guard=object;
    if (enter(guard)) return 0;
    uint64_t result=0;
    if (!__atomic_load_n(&guard->fault,__ATOMIC_ACQUIRE)) {
        if (!binding_valid(guard) || !source_valid(&guard->binding)) (void)latch(guard,MIYAKO_MOVIE_FILE_DRIFT_R82);
        else if (guard->open) result=guard->binding.snapshot.member.bytes;
    }
    leave(guard);return result;
}
int miyako_movie_file_guard_init_r82(MiyakoMovieFileGuardR82 *guard,
    MiyakoChunkReaderR71 *source,uint8_t *chunk_work,uint8_t *request_work,size_t request_work_size)
{
    static const MiyakoMovieFileGuardR82 empty={0};
    if (!guard || !source || !chunk_work || !request_work || request_work_size<65536 ||
        request_work_size>0x7fffffffu || source->ready!=1 || source->busy || source->fault || !source->read ||
        source->member.kind!=8 || strcmp(source->member.path,"port_media/movie/miyako.mp4") ||
        !source->member.bytes || source->member.bytes>0x7fffffffu || !source->catalog.wire ||
        source->catalog.size<128 || source->catalog.size>128u+8192u*256u+131072u*32u ||
        memcmp(guard,&empty,sizeof(empty))) return MIYAKO_MOVIE_FILE_INVALID_R82;
    const void *ranges[]={guard,source,source->catalog.wire,chunk_work,request_work};
    size_t sizes[]={sizeof(*guard),sizeof(*source),source->catalog.size,MIYAKO_CHUNK_WORK_R71,request_work_size};
    for (unsigned i=0;i<5;++i) for (unsigned j=i+1;j<5;++j)
        if (overlap(ranges[i],sizes[i],ranges[j],sizes[j])) return MIYAKO_MOVIE_FILE_INVALID_R82;
    MiyakoMovieFileBindingR82 binding={0};binding.source=source;binding.snapshot=*source;
    binding.chunk_work=chunk_work;binding.request_work=request_work;binding.request_work_size=request_work_size;
    if (!source_valid(&binding)) return MIYAKO_MOVIE_FILE_DRIFT_R82;
    guard->binding=binding; hash(&guard->binding,sizeof(guard->binding),guard->binding_sha256);
    guard->self=guard;guard->fault=0;guard->lock=0;guard->open=0;guard->ready=1;return 0;
}
int miyako_movie_file_guard_replacement_r82(MiyakoMovieFileGuardR82 *guard,MiyakoMovieFileReplacementR80 *replacement)
{
    int result=enter(guard);if (result) return result;
    if (!binding_valid(guard)) result=latch(guard,MIYAKO_MOVIE_FILE_DRIFT_R82);
    else if (!replacement || protected_output(guard,&guard->binding,replacement,sizeof(*replacement))) result=MIYAKO_MOVIE_FILE_INVALID_R82;
    else if ((result=__atomic_load_n(&guard->fault,__ATOMIC_ACQUIRE))==0)
        *replacement=(MiyakoMovieFileReplacementR80){guard,open_file,close_file,read_offset,size_file};
    leave(guard);return result;
}
int miyako_movie_file_guard_observe_r82(MiyakoMovieFileGuardR82 *guard,unsigned *open,int *fault)
{
    int result=enter(guard);if (result) return result;
    if (!binding_valid(guard)) result=latch(guard,MIYAKO_MOVIE_FILE_DRIFT_R82);
    else if (!open || !fault || protected_output(guard,&guard->binding,open,sizeof(*open)) ||
        protected_output(guard,&guard->binding,fault,sizeof(*fault)) || overlap(open,sizeof(*open),fault,sizeof(*fault)))
        result=MIYAKO_MOVIE_FILE_INVALID_R82;
    else { *open=guard->open;*fault=__atomic_load_n(&guard->fault,__ATOMIC_ACQUIRE); }
    leave(guard);return result;
}
