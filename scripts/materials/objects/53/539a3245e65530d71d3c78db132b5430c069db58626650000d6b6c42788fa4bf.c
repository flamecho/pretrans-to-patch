/* Jewelic Nightmare exact-source XOR delta installer; authored for this patch.
 * No game assets or cryptographic title keys are compiled into this program.
 */
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#include <windows.h>
#include <commdlg.h>
#include <bcrypt.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>
#include "release_identity.h"

#define CHUNK (4u*1024u*1024u)
static int interactive;

static void message(const wchar_t *s) {
    DWORD written;
    HANDLE console=GetStdHandle(STD_OUTPUT_HANDLE);
    DWORD mode;
    if (GetConsoleMode(console,&mode)) {
        WriteConsoleW(console,s,(DWORD)wcslen(s),&written,NULL);
        WriteConsoleW(console,L"\r\n",2,&written,NULL);
    } else {
        int size=WideCharToMultiByte(CP_UTF8,0,s,-1,NULL,0,NULL,NULL);
        char *text=malloc(size);
        WideCharToMultiByte(CP_UTF8,0,s,-1,text,size,NULL,NULL);
        WriteFile(console,text,size-1,&written,NULL);
        WriteFile(console,"\r\n",2,&written,NULL);free(text);
    }
}

static int finish(int code,const wchar_t *text) {
    message(text);
    if(interactive){message(L"按回车键关闭窗口。");wchar_t line[8];fgetws(line,8,stdin);}
    return code;
}

static int read_exact(HANDLE h,void *buf,DWORD length) {
    DWORD n=0;return ReadFile(h,buf,length,&n,NULL)&&n==length;
}
static int write_exact(HANDLE h,const void *buf,DWORD length) {
    DWORD n=0;return WriteFile(h,buf,length,&n,NULL)&&n==length;
}
static int seek_file(HANDLE h,uint64_t at) {
    LARGE_INTEGER pos;pos.QuadPart=at;return SetFilePointerEx(h,pos,NULL,FILE_BEGIN);
}
static uint64_t file_size(HANDLE h) {
    LARGE_INTEGER size;if(!GetFileSizeEx(h,&size))return UINT64_MAX;return size.QuadPart;
}

static int digest(HANDLE file,unsigned char result[32]) {
    BCRYPT_ALG_HANDLE alg=NULL;BCRYPT_HASH_HANDLE hash=NULL;DWORD object_size=0,got;
    unsigned char *object=NULL,*buf=NULL;int ok=0;
    if(BCryptOpenAlgorithmProvider(&alg,BCRYPT_SHA256_ALGORITHM,NULL,0)<0)goto done;
    if(BCryptGetProperty(alg,BCRYPT_OBJECT_LENGTH,(PUCHAR)&object_size,sizeof(object_size),&got,0)<0)goto done;
    object=malloc(object_size);buf=malloc(CHUNK);if(!object||!buf)goto done;
    if(BCryptCreateHash(alg,&hash,object,object_size,NULL,0,0)<0)goto done;
    if(!seek_file(file,0))goto done;
    do {
        if(!ReadFile(file,buf,CHUNK,&got,NULL))goto done;
        if(got&&BCryptHashData(hash,buf,got,0)<0)goto done;
    } while(got);
    if(BCryptFinishHash(hash,result,32,0)<0)goto done;
    ok=1;
done:
    if(hash)BCryptDestroyHash(hash);
    if(alg)BCryptCloseAlgorithmProvider(alg,0);
    free(object);free(buf);return ok;
}

static int equal_hash(const unsigned char *hash,const char *hex) {
    for(int i=0;i<32;i++){unsigned int v;if(sscanf(hex+i*2,"%2x",&v)!=1||hash[i]!=(unsigned char)v)return 0;}
    return 1;
}

int wmain(int argc,wchar_t **argv) {
    SetConsoleTitleW(L"Jewelic Nightmare 简体中文补丁 v1.0.0");
    interactive=argc==1;
    wchar_t source[32768]={0},target[32768]={0},partial[32768]={0},payload[32768]={0};
    if(argc>3)return finish(2,L"用法：补丁工具.exe 原版.iso [输出.iso]");
    if(argc>=2){if(wcslen(argv[1])>32000)return finish(2,L"输入路径过长。");wcscpy(source,argv[1]);}
    else {
        OPENFILENAMEW dialog={0};dialog.lStructSize=sizeof(dialog);dialog.lpstrFile=source;
        dialog.nMaxFile=32000;dialog.lpstrFilter=L"PSP ISO 镜像\0*.iso\0所有文件\0*.*\0";
        dialog.lpstrTitle=L"选择原版 Jewelic Nightmare ISO（ULJM06326）";
        dialog.Flags=OFN_FILEMUSTEXIST|OFN_PATHMUSTEXIST|OFN_NOCHANGEDIR;
        if(!GetOpenFileNameW(&dialog))return finish(2,L"已取消，未生成文件。");
    }
    if(argc==3){if(wcslen(argv[2])>32000)return finish(2,L"输出路径过长。");wcscpy(target,argv[2]);}
    else {
        wcscpy(target,source);wchar_t *dot=wcsrchr(target,L'.'),*slash=wcsrchr(target,L'\\');
        if(dot&&(!slash||dot>slash))*dot=0;
        wcscat(target,L"_简体中文_v1.0.0.iso");
    }
    wcscpy(partial,target);wcscat(partial,L".partial");
    if(!_wcsicmp(source,target)||!_wcsicmp(source,partial))return finish(3,L"原版与输出路径必须不同。");
    if(GetFileAttributesW(target)!=INVALID_FILE_ATTRIBUTES||GetFileAttributesW(partial)!=INVALID_FILE_ATTRIBUTES)
        return finish(3,L"输出文件或同名 .partial 文件已存在，请选择新的输出名称。");
    DWORD path_size=GetModuleFileNameW(NULL,payload,32768);
    if(!path_size||path_size>=32768)return finish(3,L"无法确定补丁工具所在目录。");
    wchar_t *last=wcsrchr(payload,L'\\');if(!last)return finish(3,L"补丁路径无效。");
    if(last-payload>32600)return finish(3,L"补丁工具路径过长。");
    wcscpy(last+1,L"Jewelic_Nightmare_v1.0.0.jndelta");
    HANDLE in=CreateFileW(source,GENERIC_READ,FILE_SHARE_READ,NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
    HANDLE delta=CreateFileW(payload,GENERIC_READ,FILE_SHARE_READ,NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
    if(in==INVALID_HANDLE_VALUE||delta==INVALID_HANDLE_VALUE)return finish(4,L"无法读取原版 ISO 或配套 .jndelta。请先完整解压补丁包。");
    unsigned char hash[32],header[100];
    message(L"正在核验原版镜像……");
    if(file_size(in)!=SOURCE_SIZE||!digest(in,hash)||!equal_hash(hash,SOURCE_SHA256))
        return finish(5,L"原版镜像校验不符。仅支持说明文件所列原版，未生成输出文件。");
    message(L"正在核验补丁数据……");
    if(file_size(delta)!=DELTA_SIZE||!digest(delta,hash)||!equal_hash(hash,DELTA_SHA256))
        return finish(6,L"补丁数据校验失败，请重新完整解压补丁包。未生成输出文件。");
    seek_file(delta,0);
    if(!read_exact(delta,header,100)||memcmp(header,"JNDELTA1",8))return finish(6,L"补丁格式无效。");
    uint64_t source_size,target_size;uint32_t records,version;
    memcpy(&source_size,header+8,8);memcpy(&target_size,header+16,8);
    memcpy(&records,header+88,4);memcpy(&version,header+92,4);
    if(source_size!=SOURCE_SIZE||target_size!=TARGET_SIZE||version!=1||records!=DELTA_RECORDS||
       !equal_hash(header+24,SOURCE_SHA256)||!equal_hash(header+56,TARGET_SHA256))
        return finish(6,L"补丁版本不符。");
    // Validate all record bounds before creating any output.
    uint64_t previous=0;
    for(uint32_t r=0;r<records;r++){
        uint64_t entry[2];if(!read_exact(delta,entry,16))return finish(6,L"补丁记录不完整。");
        if(!entry[1]||entry[0]<previous||entry[0]>target_size||entry[1]>target_size-entry[0])
            return finish(6,L"补丁记录范围无效。");
        previous=entry[0]+entry[1];LARGE_INTEGER step;step.QuadPart=entry[1];
        if(!SetFilePointerEx(delta,step,NULL,FILE_CURRENT))return finish(6,L"补丁读取失败。");
    }
    LARGE_INTEGER position,zero;zero.QuadPart=0;SetFilePointerEx(delta,zero,&position,FILE_CURRENT);
    if((uint64_t)position.QuadPart!=DELTA_SIZE)return finish(6,L"补丁长度无效。");
    HANDLE out=CreateFileW(partial,GENERIC_READ|GENERIC_WRITE,0,NULL,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,NULL);
    if(out==INVALID_HANDLE_VALUE)return finish(7,L"无法创建输出镜像，请检查目录权限和剩余空间。");
    unsigned char *buf=malloc(CHUNK),*mask=malloc(CHUNK);
    if(!buf||!mask)return finish(8,L"内存不足；已生成的 .partial 文件可手动移入回收站。");
    message(L"正在生成汉化镜像副本……");seek_file(in,0);
    uint64_t remain=source_size;
    while(remain){DWORD n=(DWORD)(remain>CHUNK?CHUNK:remain);
        if(!read_exact(in,buf,n)||!write_exact(out,buf,n))return finish(8,L"镜像复制失败；原版保留，.partial 文件未完成。");
        remain-=n;
    }
    if(!seek_file(out,target_size)||!SetEndOfFile(out))return finish(8,L"镜像扩展失败。");
    seek_file(delta,100);
    for(uint32_t r=0;r<records;r++){
        uint64_t entry[2];read_exact(delta,entry,16);uint64_t cursor=entry[0];remain=entry[1];
        while(remain){DWORD n=(DWORD)(remain>CHUNK?CHUNK:remain);memset(buf,0,n);
            if(cursor<source_size){DWORD original=(DWORD)((source_size-cursor)<n?(source_size-cursor):n);
                if(!seek_file(in,cursor)||!read_exact(in,buf,original))return finish(8,L"读取原版镜像失败。");}
            if(!read_exact(delta,mask,n))return finish(8,L"读取补丁数据失败。");
            for(DWORD i=0;i<n;i++)buf[i]^=mask[i];
            if(!seek_file(out,cursor)||!write_exact(out,buf,n))return finish(8,L"写入补丁失败。");
            cursor+=n;remain-=n;
        }
    }
    free(buf);free(mask);FlushFileBuffers(out);
    message(L"正在核验完整汉化镜像……");
    if(file_size(out)!=TARGET_SIZE||!digest(out,hash)||!equal_hash(hash,TARGET_SHA256))
        return finish(9,L"输出镜像校验失败，.partial 文件不可使用；原版镜像保留。");
    CloseHandle(out);CloseHandle(delta);CloseHandle(in);
    if(!MoveFileExW(partial,target,MOVEFILE_WRITE_THROUGH))return finish(10,L"镜像已验证，但重命名失败，请保留 .partial 文件并检查输出目录。");
    message(L"汉化镜像生成成功：");message(target);
    return finish(0,L"原版 ISO 已保留。本补丁未进行游戏运行测试，请按说明验证显示、语音与存档。");
}
