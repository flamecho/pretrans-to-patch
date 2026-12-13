raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re, textwrap
SRC = open(_ptp_config.value('input_0649c552f9'), encoding='utf-8', errors='replace').read()

def grab(name):
    m = re.search(re.escape(name) + '\\s*\\[\\]\\s*=\\s*\\{(.*?)\\}\\s*;', SRC, re.S)
    return [int(x, 16) for x in re.findall('0x[0-9A-Fa-f]+', m.group(1))]
S = [grab('SBOX_TABLE%d' % i) for i in (1, 2, 3, 4)]
m = re.search('KEYS\\s*\\[KEY_COUNT\\]\\s*\\[56\\]\\s*=\\s*\\{(.*?)\\n\\};', SRC, re.S)
KEYS = [[int(x, 16) for x in re.findall('0x[0-9A-Fa-f]{8}', g)] for g in re.findall('\\{([^{}]*)\\}', m.group(1))]

def fmt_list(name, vals, per=8):
    out = [name + ' = [']
    for i in range(0, len(vals), per):
        out.append('    ' + ','.join(('0x%08X' % v for v in vals[i:i + per])) + ',')
    out.append(']')
    return '\n'.join(out)
parts = []
parts.append('#!/usr/bin/env python3')
parts.append('"""Malie System (GreenWood) 通用提取工具 —— OmegaVampire repack / 断罪のマリア 实证.')
parts.append('')
parts.append('能力：')
parts.append('  1) 从 WinRAR SFX(.exe) 切出内嵌 RAR5（可选）；')
parts.append('  2) 解密并列出/解包 Malie 加密归档（Camellia LIBP，自动暴力 20 组密钥）；')
parts.append('  3) 解析明文编译脚本 system/exec.dat → 每『一次点击』一行文本。')
parts.append('')
parts.append('依赖：7z.exe（解 RAR）；本文件自带 Camellia S 盒与 20 组密钥调度表（源自 asmodean exdieslib）。')
parts.append('"""')
parts.append('import struct, sys, os, re, argparse, subprocess, tempfile')
parts.append('')
parts.append('# ---- Camellia S-boxes (exdieslib) ----')
for i in range(4):
    parts.append(fmt_list('SBOX%d' % (i + 1), S[i]))
parts.append('')
parts.append('# ---- precomputed key schedules ----')
parts.append('KEYS = [')
for k in KEYS:
    parts.append('  [')
    for i in range(0, 56, 8):
        parts.append('    ' + ','.join(('0x%08X' % v for v in k[i:i + 8])) + ',')
    parts.append('  ],')
parts.append(']')
parts.append('')
parts.append(_ptp_config.value('text_data_43d125835e'))
out = '\n'.join(parts) + '\n'
open(_ptp_config.value('input_41d728ea2f'), 'w', encoding='utf-8').write(out)
print('wrote tools/malie_extract.py', len(out), 'bytes')
