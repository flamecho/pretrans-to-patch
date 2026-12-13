"""Trim verified zero-alpha trailing padding, preserving every ink pixel."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_4926b2fba5 as _ptp_config
from pathlib import Path
import sys, json, struct, hashlib
import numpy as np
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK), _ptp_config.value('input_f21e174a5e')]
from bws_ffu_font import read_uf, write_uf, utf8key
from make_font_comparison import decode
import ghp_font_repair as native
native.WORK = WORK

def sha(b):
    return hashlib.sha256(b).hexdigest()

def main():
    p = WORK / 'fonts/advfont.ffu'
    data = p.read_bytes()
    f = read_uf(data)
    changes = []
    for c, target_width in {'「': 77, '…': 77, '！': 40, '？': 48, '」': 40}.items():
        i = f.mapping[utf8key(c)]
        w, h, b = f.glyphs[i]
        if w == target_width:
            continue
        assert w >= target_width
        before = decode(w, h, b, f.prefix)
        assert before.getchannel('A').crop((target_width, 0, w, h)).getextrema() == (0, 0)
        a = np.frombuffer(b, dtype=np.uint8).reshape(h, -1)
        idx = np.empty((h, a.shape[1] * 2), dtype=np.uint8)
        idx[:, ::2] = a >> 4
        idx[:, 1::2] = a & 15
        t = next((i for i in range(16) if f.prefix[8 + i * 4 + 3] == 0))
        crop = np.full((h, (target_width + 7) // 8 * 8), t, dtype=np.uint8)
        crop[:, :target_width] = idx[:, :target_width]
        packed = (crop[:, ::2] << 4 | crop[:, 1::2]).tobytes()
        after = decode(target_width, h, packed, f.prefix)
        assert after.tobytes() == before.crop((0, 0, target_width, h)).tobytes()
        f.glyphs[i] = (target_width, h, packed)
        changes.append({'character': c, 'old_width': w, 'new_width': target_width, 'ink_pixels_unchanged': True, 'trailing_alpha_max': 0})
    if not changes:
        return
    result = write_uf(f)
    setting = json.loads((WORK / 'fonts/advfont.json').read_text('utf-8'))
    for rec in setting['font']['sample_records']:
        c = rec['character']
        w, h, b = f.glyphs[f.mapping[utf8key(c)]]
        assert sha(struct.pack('>BBHI', w, h, len(b), 0) + b) == rec['sha256']
    required = set(json.loads((WORK / 'required_characters.json').read_text('utf-8')))
    setting.setdefault('punctuation_padding_refinement', []).extend(changes)
    setting['sha256'] = sha(result)
    setting['native'] = native.native_font_proof(result, required)
    p.write_bytes(result)
    (WORK / 'fonts/advfont.json').write_text(json.dumps(setting, ensure_ascii=False, indent=2), encoding='utf-8')
    report = json.loads((WORK / 'font_build_report.json').read_text('utf-8'))
    report['advfont'] = setting
    (WORK / 'font_build_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('trimmed zero-alpha right padding', changes, flush=True)
if __name__ == '__main__':
    main()
