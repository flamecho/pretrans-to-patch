#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#include "patch_core.h"
#include "file_manifest.h"
#include <bcrypt.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>
#include <stdarg.h>

#define CHUNK (4u * 1024u * 1024u)
#define SECTOR 2048u
typedef struct {
    const patch_job *job;
    int percent;
    const wchar_t *status;
} run_state;

static void emit(run_state *s, int percent, const wchar_t *status, const wchar_t *log) {
    s->percent = percent;
    s->status = status;
    if (s->job->notify) s->job->notify(s->job->context, percent, status, log);
}
static void logf_w(run_state *s, const wchar_t *format, ...) {
    wchar_t text[35000];
    va_list args;
    va_start(args, format);
    _vsnwprintf(text, sizeof(text) / sizeof(text[0]) - 1, format, args);
    va_end(args);
    text[34999] = 0;
    emit(s, s->percent, s->status, text);
}
static void win_error(run_state *s, const wchar_t *operation) {
    DWORD code = GetLastError();
    wchar_t text[512] = {0};
    FormatMessageW(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS,
                   NULL, code, 0, text, 512, NULL);
    logf_w(s, L"错误：%ls（Windows %lu：%ls）", operation, (unsigned long)code, text);
}
static int canceled(run_state *s) {
    return s->job->cancel_event && WaitForSingleObject(s->job->cancel_event, 0) == WAIT_OBJECT_0;
}
static uint16_t le16(const unsigned char *p) {
    return (uint16_t)(p[0] | (p[1] << 8));
}
static uint32_t le32(const unsigned char *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
static uint32_t be32(const unsigned char *p) {
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | p[3];
}
static uint64_t le64(const unsigned char *p) {
    return le32(p) | ((uint64_t)le32(p + 4) << 32);
}
static int equal_hash(const unsigned char *hash, const char *hex) {
    static const char digits[] = "0123456789abcdef";
    for (unsigned int i = 0; i < 32; ++i)
        if (hex[i * 2] != digits[hash[i] >> 4] || hex[i * 2 + 1] != digits[hash[i] & 15]) return 0;
    return 1;
}
static void hash_text(const unsigned char *hash, wchar_t text[65]) {
    static const wchar_t digits[] = L"0123456789abcdef";
    for (int i = 0; i < 32; ++i) {
        text[i * 2] = digits[hash[i] >> 4];
        text[i * 2 + 1] = digits[hash[i] & 15];
    }
    text[64] = 0;
}
static int seek_file(HANDLE file, uint64_t at) {
    LARGE_INTEGER pos;
    pos.QuadPart = (LONGLONG)at;
    return SetFilePointerEx(file, pos, NULL, FILE_BEGIN);
}
static int read_exact(HANDLE file, void *data, DWORD length) {
    DWORD got = 0;
    if (!ReadFile(file, data, length, &got, NULL)) return 0;
    if (got != length) { SetLastError(ERROR_HANDLE_EOF); return 0; }
    return 1;
}
static int write_exact(HANDLE file, const void *data, DWORD length) {
    DWORD got = 0;
    if (!WriteFile(file, data, length, &got, NULL)) return 0;
    if (got != length) { SetLastError(ERROR_WRITE_FAULT); return 0; }
    return 1;
}
static int read_at(HANDLE file, uint64_t offset, void *data, DWORD length) {
    return seek_file(file, offset) && read_exact(file, data, length);
}
static uint64_t size_of(HANDLE file) {
    LARGE_INTEGER size;
    if (!GetFileSizeEx(file, &size)) return UINT64_MAX;
    return (uint64_t)size.QuadPart;
}

/* Same streaming hash path for the embedded payload and both images. */
static int digest(run_state *s, HANDLE file, const unsigned char *memory,
                  uint64_t file_offset, uint64_t length, int low, int high, unsigned char result[32]) {
    BCRYPT_ALG_HANDLE alg = NULL;
    BCRYPT_HASH_HANDLE hash = NULL;
    unsigned char *object = NULL, *buffer = NULL;
    DWORD object_size = 0, got = 0;
    int ok = 0;
    if (BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, NULL, 0) < 0 ||
        BCryptGetProperty(alg, BCRYPT_OBJECT_LENGTH, (PUCHAR)&object_size,
                          sizeof(object_size), &got, 0) < 0) goto done;
    object = malloc(object_size);
    if (!memory) buffer = malloc(CHUNK);
    if (!object || (!memory && !buffer)) goto done;
    if (BCryptCreateHash(alg, &hash, object, object_size, NULL, 0, 0) < 0) goto done;
    if (!memory && !seek_file(file, file_offset)) goto done;
    for (uint64_t at = 0; at < length;) {
        if (canceled(s)) goto done;
        DWORD n = (DWORD)((length - at) > CHUNK ? CHUNK : length - at);
        const unsigned char *data = memory ? memory + at : buffer;
        if (!memory && !read_exact(file, buffer, n)) { win_error(s, L"读取镜像失败"); goto done; }
        if (BCryptHashData(hash, (PUCHAR)data, n, 0) < 0) goto done;
        at += n;
        int value = low + (int)((high - low) * at / length);
        if (value != s->percent) emit(s, value, s->status, NULL);
    }
    if (BCryptFinishHash(hash, result, 32, 0) < 0) goto done;
    ok = 1;
done:
    if (!ok && !canceled(s)) logf_w(s, L"错误：SHA-256 计算未完成，无法确认文件完整性。");
    if (hash) BCryptDestroyHash(hash);
    if (alg) BCryptCloseAlgorithmProvider(alg, 0);
    free(object);
    free(buffer);
    return ok;
}

#include "iso_core.inc"

typedef struct { uint64_t positions[FILE_COUNT], physical, volume; } patch_plan;
static int validate_delta(run_state *s) {
    const unsigned char *data = s->job->delta;
    uint64_t length = s->job->delta_size;
    unsigned char hash[32], seen[FILE_COUNT] = {0};
    if (!data || length != DELTA_SIZE) {
        logf_w(s, L"错误：内嵌文件补丁缺失或长度不符，请重新获取完整工具。"); return 0;
    }
    if (!digest(s, INVALID_HANDLE_VALUE, data, 0, length, 24, 28, hash)) return 0;
    if (!equal_hash(hash, DELTA_SHA256) || memcmp(data, "JNFILES2", 8) || le32(data+8) != 2 || le32(data+12) != PATCH_COUNT) {
        logf_w(s, L"错误：内嵌文件补丁的 SHA-256 或版本不符，请重新获取完整工具。"); return 0;
    }
    uint64_t at = 16;
    for (unsigned int r = 0; r < PATCH_COUNT; ++r) {
        if (length - at < 24) goto invalid;
        unsigned int i = le32(data+at);
        if (i >= FILE_COUNT || seen[i] || le32(data+at+4)) goto invalid;
        const file_identity *id = &identities[i];
        if (le64(data+at+8) != id->source_size || le64(data+at+16) != id->target_size || id->payload != at+24) goto invalid;
        at += 24;
        if (id->target_size > length-at) goto invalid;
        seen[i] = 1; at += id->target_size;
    }
    if (at != length) goto invalid;
    for (unsigned int i = 0; i < FILE_COUNT; ++i) if (!!identities[i].payload != !!seen[i]) goto invalid;
    logf_w(s, L"内嵌文件相对差分完整性检查通过（4 个修改文件）。");
    return 1;
invalid:
    logf_w(s, L"错误：内嵌文件补丁记录损坏或越界。"); return 0;
}
static int make_plan(run_state *s, const iso_image *iso, patch_plan *plan) {
    plan->physical = iso->physical; plan->volume = iso->volume;
    uint64_t append = sector_end(iso->physical > iso->volume ? iso->physical : iso->volume);
    for (unsigned int i = 0; i < FILE_COUNT; ++i) {
        const file_identity *id = &identities[i];
        uint64_t start = (uint64_t)iso->files[i].entry.lba * SECTOR;
        plan->positions[i] = start;
        if (!id->payload) continue;
        uint64_t end = sector_end(start + id->target_size);
        int conflict = 0;
        for (unsigned int j = 0; j < iso->span_count; ++j)
            if (overlaps(start, end, iso->spans[j].start, iso->spans[j].end)) conflict = 1;
        for (unsigned int j = 0; j < FILE_COUNT; ++j) if (j != i) {
            iso_entry e = iso->files[j].entry;
            uint64_t other = (uint64_t)e.lba * SECTOR;
            if (overlaps(start, end, other, sector_end(other+e.size))) conflict = 1;
            if (j < i && identities[j].payload && overlaps(start, end, plan->positions[j], sector_end(plan->positions[j]+identities[j].target_size))) conflict = 1;
        }
        if (conflict) {
            start = append; end = sector_end(start + id->target_size);
            plan->positions[i] = start; append = end;
            logf_w(s, L"安全重定位：%hs → 新 LBA %llu（原位置扩展会碰到其他文件或元数据）。", id->path, (unsigned long long)(start/SECTOR));
        } else {
            logf_w(s, L"按当前实际位置写入：%hs，LBA %llu。", id->path, (unsigned long long)(start/SECTOR));
        }
        if (end > plan->volume) plan->volume = end;
        if (end > plan->physical) plan->physical = end;
        if (end > append) append = end;
    }
    if (plan->volume / SECTOR > UINT32_MAX || plan->physical > INT64_MAX) {
        logf_w(s, L"错误：扩展后镜像超出 ISO9660 或当前系统文件位置范围。"); return 0;
    }
    logf_w(s, L"计划输出 %llu 字节；卷内扇区 %llu。整盘大小及哈希不作为游戏版本限制。",
           (unsigned long long)plan->physical, (unsigned long long)(plan->volume/SECTOR));
    return 1;
}
static int write_metadata(run_state *s, HANDLE out, const iso_image *iso, const patch_plan *plan) {
    unsigned char data[16];
    for (unsigned int i = 0; i < FILE_COUNT; ++i) {
        const file_identity *id = &identities[i];
        iso_entry e = iso->files[i].entry;
        if (!id->payload) continue;
        for (unsigned int j = 0; j < iso->files[i].count; ++j) {
            uint64_t at = iso->files[i].records[j];
            if (plan->positions[i] / SECTOR != e.lba) {
                put32(data, (uint32_t)(plan->positions[i]/SECTOR));
                if (!seek_file(out, at+2) || !write_exact(out, data, 8)) goto error;
            }
            if (id->target_size != e.size) {
                put32(data, id->target_size);
                if (!seek_file(out, at+10) || !write_exact(out, data, 8)) goto error;
            }
        }
    }
    if (plan->volume != iso->volume) {
        put32(data, (uint32_t)(plan->volume/SECTOR));
        for (unsigned int v = 0; v < iso->view_count; ++v)
            if (!seek_file(out, iso->descriptors[v]+80) || !write_exact(out, data, 8)) goto error;
    }
    return 1;
error:
    win_error(s, L"更新 ISO9660/Joliet 双端序目录及卷长度失败"); return 0;
}
static int compare_layout(run_state *s, const iso_image *old, const iso_image *now, const patch_plan *plan) {
    if (now->physical != plan->physical || now->volume != plan->volume || old->view_count != now->view_count || old->dir_count != now->dir_count)
        return structure_error(s, L"输出长度、卷或目录数量不符合写入计划");
    for (unsigned int i = 0; i < old->dir_count; ++i) {
        const iso_dir *a = &old->dirs[i], *b = &now->dirs[i];
        if (strcmp(a->path, b->path) || a->view != b->view || a->entry.lba != b->entry.lba || a->entry.size != b->entry.size)
            return structure_error(s, L"输出目录位置意外改变");
    }
    for (unsigned int i = 0; i < FILE_COUNT; ++i) {
        if ((uint64_t)now->files[i].entry.lba*SECTOR != plan->positions[i] || now->files[i].count != old->files[i].count)
            return structure_error(s, L"输出游戏文件位置或目录镜像数量不符合计划");
        for (unsigned int j = 0; j < old->files[i].count; ++j)
            if (old->files[i].records[j] != now->files[i].records[j]) return structure_error(s, L"输出目录记录意外改变");
    }
    return 1;
}

int patch_run(const patch_job *job) {
    run_state s = {job, 0, L"正在检查路径和格式"};
    HANDLE in = INVALID_HANDLE_VALUE, out = INVALID_HANDLE_VALUE;
    wchar_t *source = calloc(JN_PATH, sizeof(wchar_t)), *target = calloc(JN_PATH, sizeof(wchar_t));
    wchar_t *partial = calloc(JN_PATH, sizeof(wchar_t)), *parent = calloc(JN_PATH, sizeof(wchar_t));
    iso_image *original = calloc(1, sizeof(iso_image)), *verified = calloc(1, sizeof(iso_image));
    patch_plan plan = {0};
    unsigned char *buffer = NULL, hash[32];
    int result = 1, made_partial = 0, committed = 0;
    emit(&s, 0, s.status, L"开始处理。汉化补丁 v1.0.1；可视化工具 v1.4.0（内部文件匹配 / 动态位置）。");
    if (!source || !target || !partial || !parent || !original || !verified) { logf_w(&s, L"错误：内存不足。"); goto done; }
    if (!job->source || !*job->source || !job->target || !*job->target) {
        logf_w(&s, L"错误：请分别选择原版 ISO 和汉化 ISO 的输出路径。"); goto done;
    }
    DWORD a = GetFullPathNameW(job->source, JN_PATH, source, NULL);
    DWORD b = GetFullPathNameW(job->target, JN_PATH, target, NULL);
    if (!a || !b || a > JN_PATH-32 || b > JN_PATH-32) { logf_w(&s, L"错误：文件路径无效或过长。"); goto done; }
    wcscpy(partial, target); wcscat(partial, L".partial");
    if (!_wcsicmp(source, target) || !_wcsicmp(source, partial)) { logf_w(&s, L"错误：原版与输出路径必须不同，请选择新的输出文件名。"); goto done; }
    const wchar_t *dot = wcsrchr(target, L'.');
    if (!dot || _wcsicmp(dot, L".iso")) { logf_w(&s, L"错误：输出文件必须使用 .iso 扩展名。"); goto done; }
    if (GetFileAttributesW(target) != INVALID_FILE_ATTRIBUTES || GetFileAttributesW(partial) != INVALID_FILE_ATTRIBUTES) {
        logf_w(&s, L"错误：输出 ISO 或同名 .partial 已存在。为保护已有文件，请另选名称；未完成文件可手动移入回收站。"); goto done;
    }
    wcscpy(parent, target);
    wchar_t *slash = wcsrchr(parent, L'\\');
    if (!slash) { logf_w(&s, L"错误：输出路径缺少目录。"); goto done; }
    slash[1] = 0;
    DWORD attributes = GetFileAttributesW(parent);
    if (attributes == INVALID_FILE_ATTRIBUTES || !(attributes & FILE_ATTRIBUTE_DIRECTORY)) { logf_w(&s, L"错误：输出目录不存在，请选择已有文件夹。"); goto done; }
    in = CreateFileW(source, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (in == INVALID_HANDLE_VALUE) { win_error(&s, L"无法打开原版 ISO，请检查文件存在、读取权限及占用情况"); goto done; }
    logf_w(&s, L"原版：%ls", source); logf_w(&s, L"输出：%ls", target);
    if (!scan_iso(&s, in, original)) goto done;
    logf_w(&s, L"ISO9660 / Joliet 结构通过：%u 个目录视图，26 个游戏文件；镜像实际 %llu 字节。",
           original->view_count, (unsigned long long)original->physical);
    emit(&s, 2, L"正在核对 26 个内部游戏文件", L"逐文件校验内容；整盘大小、填充、时间戳和原文件位置不参与版本匹配。");
    if (!verify_members(&s, in, original, 0, 2, 24)) goto done;
    emit(&s, 24, L"正在校验内嵌补丁", L"全部 26 个内部游戏文件与支持的日版 ULJM06326 一致。");
    if (!validate_delta(&s) || !make_plan(&s, original, &plan) || canceled(&s)) goto done;
    ULARGE_INTEGER available;
    if (!GetDiskFreeSpaceExW(parent, &available, NULL, NULL)) { win_error(&s, L"无法检查输出目录的可用空间"); goto done; }
    if (available.QuadPart < plan.physical + 16u*1024u*1024u) {
        logf_w(&s, L"错误：输出磁盘可用空间不足；本镜像至少需要 %llu 字节（含安全余量）。", (unsigned long long)(plan.physical+16u*1024u*1024u)); goto done;
    }
    buffer = malloc(CHUNK);
    if (!buffer) { logf_w(&s, L"错误：内存不足。"); goto done; }
    out = CreateFileW(partial, GENERIC_READ|GENERIC_WRITE, 0, NULL, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, NULL);
    if (out == INVALID_HANDLE_VALUE) { win_error(&s, L"无法创建临时输出，请检查目录权限或文件占用"); goto done; }
    made_partial = 1;
    logf_w(&s, L"临时文件：%ls（校验通过前不会作为正式 ISO）", partial);
    emit(&s, 28, L"正在复制当前原版 ISO", NULL);
    if (!seek_file(in, 0)) { win_error(&s, L"无法定位原版开头"); goto done; }
    for (uint64_t at = 0; at < original->physical;) {
        if (canceled(&s)) goto done;
        DWORD n = (DWORD)((original->physical-at) > CHUNK ? CHUNK : original->physical-at);
        if (!read_exact(in, buffer, n) || !write_exact(out, buffer, n)) { win_error(&s, L"复制镜像失败"); goto done; }
        at += n;
        int p = 28 + (int)(32*at/original->physical);
        if (p != s.percent) emit(&s, p, s.status, NULL);
    }
    if (plan.physical > original->physical && (!seek_file(out, plan.physical) || !SetEndOfFile(out))) { win_error(&s, L"无法扩展汉化镜像"); goto done; }
    emit(&s, 60, L"正在按实际文件位置写入汉化", NULL);
    uint64_t total = 0, payload_bytes = DELTA_SIZE-16-PATCH_COUNT*24u;
    for (unsigned int r = 0; r < FILE_COUNT; ++r) {
        const file_identity *id = &identities[r];
        if (!id->payload) continue;
        for (uint64_t at = 0; at < id->target_size;) {
            if (canceled(&s)) goto done;
            DWORD n = (DWORD)((id->target_size-at) > CHUNK ? CHUNK : id->target_size-at);
            memset(buffer, 0, n);
            if (at < id->source_size) {
                DWORD original_bytes = (DWORD)((id->source_size-at) < n ? id->source_size-at : n);
                if (!read_at(in, (uint64_t)original->files[r].entry.lba*SECTOR+at, buffer, original_bytes)) { win_error(&s, L"读取原版游戏文件失败"); goto done; }
            }
            for (DWORD i = 0; i < n; ++i) buffer[i] ^= job->delta[id->payload+at+i];
            if (!seek_file(out, plan.positions[r]+at) || !write_exact(out, buffer, n)) { win_error(&s, L"写入汉化游戏文件失败"); goto done; }
            at += n; total += n;
            int p = 60 + (int)(12*total/payload_bytes);
            if (p != s.percent) emit(&s, p, s.status, NULL);
        }
    }
    if (!write_metadata(&s, out, original, &plan)) goto done;
    emit(&s, 72, L"正在回读输出目录及全部游戏文件", L"刷新磁盘，重新解析输出 ISO，并逐文件确认四个汉化资源和其余未变文件。");
    if (!FlushFileBuffers(out)) { win_error(&s, L"刷新输出文件失败，无法确认已完整写入"); goto done; }
    if (!scan_iso(&s, out, verified) || !compare_layout(&s, original, verified, &plan) || !verify_members(&s, out, verified, 1, 72, 96)) goto done;
    emit(&s, 96, L"正在记录输出完整性摘要", L"全部 26 个输出游戏文件校验通过；整盘 SHA-256 仅供记录，不限定某一镜像排布。");
    if (!digest(&s, out, NULL, 0, plan.physical, 96, 99, hash)) goto done;
    wchar_t hex[65]; hash_text(hash, hex); logf_w(&s, L"汉化 ISO SHA-256（记录用）：%ls", hex);
    if (canceled(&s)) goto done;
    BY_HANDLE_FILE_INFORMATION before, after;
    if (!GetFileInformationByHandle(out, &before)) { win_error(&s, L"无法记录输出文件身份"); goto done; }
    CloseHandle(out); out = INVALID_HANDLE_VALUE;
    emit(&s, 99, L"正在保存已验证的汉化 ISO", NULL);
    if (!MoveFileExW(partial, target, MOVEFILE_WRITE_THROUGH)) { win_error(&s, L"镜像已验证，但保存正式文件名失败，请保留 .partial 并检查输出位置"); goto done; }
    committed = 1;
    out = CreateFileW(target, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (out == INVALID_HANDLE_VALUE || size_of(out) != plan.physical || !GetFileInformationByHandle(out, &after) ||
        before.dwVolumeSerialNumber != after.dwVolumeSerialNumber || before.nFileIndexHigh != after.nFileIndexHigh || before.nFileIndexLow != after.nFileIndexLow) {
        logf_w(&s, L"错误：无法确认正式输出仍为刚才验证的文件；请检查输出路径或磁盘，勿直接使用。"); goto done;
    }
    logf_w(&s, L"已确认正式输出存在，大小 %llu 字节，26 个内部游戏文件及目录全部符合预期。", (unsigned long long)plan.physical);
    logf_w(&s, L"汉化 ISO：%ls", target);
    emit(&s, 100, L"完成：汉化 ISO 已生成并通过完整校验", L"处理成功。原版 ISO 保留。可点击“打开输出文件夹”查看成品。");
    result = 0;
done:
    if (out != INVALID_HANDLE_VALUE) CloseHandle(out);
    if (in != INVALID_HANDLE_VALUE) CloseHandle(in);
    if (result && canceled(&s) && !committed) { result = 2; emit(&s, s.percent, L"已取消", L"已取消处理，未生成正式汉化 ISO。"); }
    else if (result) emit(&s, s.percent, L"处理失败：请查看下方具体原因", NULL);
    if (result && made_partial && !committed) logf_w(&s, L"未完成文件保留在：%ls。它不是可用成品，可手动移入回收站后重试，或另选输出名。", partial);
    free(source); free(target); free(partial); free(parent); free(buffer); free(original); free(verified);
    return result;
}
