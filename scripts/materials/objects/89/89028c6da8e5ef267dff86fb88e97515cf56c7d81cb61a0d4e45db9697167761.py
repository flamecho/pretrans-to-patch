"""Version-locked in-place native display strings; preserve keys and diagnostics."""
import _ptp_source_config_4926b2fba5 as _ptp_config
from pathlib import Path
import json, re, sys, struct, hashlib
WORK = Path(__file__).resolve().parent
sys.path[:0] = [_ptp_config.value('input_c145143c94'), str(WORK)]
from prepare_bws_translation import translation_table, norm

def main():
    inv = json.loads((WORK / 'native_japanese_inventory.json').read_text('utf-8'))
    manual = {int(a): b.replace('\\n', '\n') for a, b in (s.split('\t', 1) for s in (WORK / 'native_manual.tsv').read_text('utf-8').splitlines())}
    original = (WORK / 'main.flat').read_bytes()
    image = bytearray((WORK / 'baseline/main.patched.flat').read_bytes())
    exact, normalized = translation_table(next(Path(_ptp_config.value('input_9754e0af0e')).glob('*Glass Heart Princess*.zip')))
    required = set(json.loads((WORK / 'required_characters.json').read_text('utf-8')))
    ledger = []
    for i, target in manual.items():
        r = inv[i]
        at = r['offset']
        source = r['source']
        method = 'current_model_direct_translation'
        hits = exact.get(source, set()) or normalized.get(norm(source), set())
        if len(hits) == 1:
            candidate = next(iter(hits))
            if not re.search('[ぁ-ヺ]', candidate) and len(candidate.encode()) <= len(source.encode()) and (re.findall('%[sdu]', candidate) == re.findall('%[sdu]', source)):
                target = candidate
                method = 'SQLite rengong context-checked'
        assert re.findall('%[sdu]', target) == re.findall('%[sdu]', source)
        old = source.encode()
        new = target.encode()
        assert len(new) <= len(old), (i, source, target, len(old), len(new))
        assert original[at:at + len(old) + 1] == old + b'\x00'
        assert image[at:at + len(old)] == old, (i, 'baseline overlap')
        image[at:at + len(old) + 1] = new.ljust(len(old) + 1, b'\x00')
        ledger.append({**r, 'translation': target, 'method': method, 'bytes': len(old) + 1})
        clean = re.sub('#[A-Za-z_0-9]+\\[[^\\]]*\\]|#n|%[sdu]', '', target)
        required.update((c for c in clean if ord(c) >= 32))
    r = inv[121]
    suffix = 'ランニング'
    at = r['offset'] + len(r['source'][:-len(suffix)].encode())
    assert original[at:at + len(suffix.encode()) + 1] == suffix.encode() + b'\x00'
    target = '跑步'
    image[at:at + len(suffix.encode()) + 1] = target.encode().ljust(len(suffix.encode()) + 1, b'\x00')
    ledger.append({'offset': at, 'source': suffix, 'translation': target, 'bytes': len(suffix.encode()) + 1, 'method': 'current_model_direct_translation'})
    required.update(target)
    (WORK / 'main.revision.flat').write_bytes(image)
    (WORK / 'reviewed_native_translations.json').write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding='utf-8')
    (WORK / 'required_characters.json').write_text(json.dumps(sorted(required), ensure_ascii=False, indent=2), encoding='utf-8')
    print('native display strings', len(ledger), 'full required chars', len(required), flush=True)
if __name__ == '__main__':
    main()
