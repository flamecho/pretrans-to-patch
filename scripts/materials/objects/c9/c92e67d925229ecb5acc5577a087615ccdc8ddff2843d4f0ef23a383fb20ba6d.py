"""Build and independently read back a native Sorayume LayeredFS story patch."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from collections import Counter, defaultdict
import hashlib
import io
import json
from pathlib import Path
import re
import tempfile
import zipfile
from PIL import Image
from audit_sorayume import sora, archive
from build_sorayume_scripts import operands, decode, CONTROL, soft_wrap
from build_distortedcode_zh import pack_archive
from sorayume_font import Mapping, glyph_box
TITLE = '0100E6A027760000'
PREFIX = f'atmosphere/contents/{TITLE}/romfs/'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def readjson(path):
    return json.loads(path.read_text('utf-8'))

def blobs(work):
    root = work / 'resources'
    font_summary = readjson(work / 'fonts_ready/proof.json')
    entries, raw = archive.load(root / 'FONTDATA.BIN', root / 'FONTDATA.ARC')
    fonts = {e['name']: archive.unpack_entry(raw, e) for e in entries}
    for name in ('FONTMARU', 'FONTMIN'):
        fonts[name] = (work / 'fonts_ready' / name).read_bytes()
        assert sha(fonts[name]) == font_summary['font_assets'][name]['sha256']
    idx, data = pack_archive(entries, fonts)
    result = {'FONTDATA.BIN': idx, 'FONTDATA.ARC': data}
    for name in ('SCRDATA.BIN', 'SCRDATA.ARC'):
        result[name] = (work / 'script_ready' / name).read_bytes()
    for p in sorted((work / 'script_ready/omake').glob('*.dat')):
        result['omake/' + p.name] = p.read_bytes()
    assert len(result) == 12
    return result

def combine(work, out):
    source = readjson(work / 'source_verification.json')
    fonts = readjson(work / 'fonts_ready/proof.json')
    script = readjson(work / 'script_ready/proof.json')
    targets = readjson(work / 'script_targets/summary.json')
    report = {'title_id': TITLE, 'version': '0.1.2', 'runtime_tested': False, 'source': source, 'scripts': script, 'source_alignment': readjson(work / 'translation_audit.json'), 'fonts': {k: v for k, v in fonts.items() if k not in ('character_encoding', 'extension')}, 'template_adaptations': targets}
    payload = blobs(work)
    with zipfile.ZipFile(out, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, data in payload.items():
            z.writestr(PREFIX + name, data)
        z.writestr('校验报告.json', json.dumps(report, ensure_ascii=False, indent=2))
        z.writestr('中文编码扩展.json', json.dumps(fonts['extension'], ensure_ascii=False, indent=2))
        z.writestr('安装说明.txt', f"ソラユメ Nintendo Switch 简体中文剧情测试补丁 v0.1.2\n适用标题 ID {TITLE}{_ptp_config.value('text_data_6cddc72fb1')}")
        z.write(Path(__file__).resolve().parents[1] / 'resources/fonts/OFL.txt', '霞鹜文楷_OFL.txt')
        z.writestr('SHA256SUMS.txt', ''.join((sha(data) + '  ' + PREFIX + name + '\n' for name, data in sorted(payload.items()))))

def verify(work, out):
    source = work / 'resources'
    expected = defaultdict(dict)
    for row in readjson(work / 'script_targets/targets.json'):
        expected[row['script']][row['offset'], row['operand']] = row['text']
    stats = Counter()
    font_expected = readjson(work / 'fonts_ready/proof.json')
    with zipfile.ZipFile(out) as z, tempfile.TemporaryDirectory(prefix='sora_zip_', dir=work) as tmp:
        assert z.testzip() is None and len(z.namelist()) == len(set(z.namelist()))
        names = {name for name in z.namelist() if name.startswith('atmosphere/')}
        sums = {name: digest for digest, name in (line.split('  ', 1) for line in z.read('SHA256SUMS.txt').decode('ascii').splitlines())}
        assert names == set(sums) and len(names) == 12
        report = json.loads(z.read('校验报告.json'))
        assert not report['runtime_tested'] and report['title_id'] == TITLE
        for name in names:
            data = z.read(name)
            assert sha(data) == sums[name]
            p = Path(tmp) / name.removeprefix(PREFIX)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)

        def arc(path, kind):
            entries, payload = archive.load(path / (kind + '.BIN'), path / (kind + '.ARC'))
            return {e['name']: archive.unpack_entry(payload, e) for e in entries}
        old = arc(source, 'SCRDATA')
        new = arc(Path(tmp), 'SCRDATA')
        assert list(old) == list(new)
        extension = json.loads(z.read('中文编码扩展.json'))
        assert extension == font_expected['extension']
        for name, old_bytes in old.items():
            before, err = sora.D.disasm(old_bytes)
            assert err is None
            new_bytes = new[name]
            after, err = sora.D.disasm(new_bytes)
            assert err is None and len(before) == len(after)
            assert old_bytes[:16] == new_bytes[:16] and old_bytes[-1:] == new_bytes[-1:] == b'\x00'
            pending = dict(expected[name])
            for a, b in zip(before, after):
                pos, op, n, ident, _ = a
                pos2, op2, n2, id2, _ = b
                assert (op, ident) == (op2, id2) and 5 <= n2 <= 255
                ops = operands(old_bytes, pos, n)
                patched_ops = operands(new_bytes, pos2, n2)
                assert len(ops) == len(patched_ops)
                for ix, ((ta, va), (tb, vb)) in enumerate(zip(ops, patched_ops)):
                    assert ta == tb
                    target = pending.pop((pos, ix), None)
                    if target is None:
                        assert va == vb, (name, ident, ix)
                    else:
                        assert ta == 3 and decode(vb, extension) == target
                        assert CONTROL.findall(va.decode('cp932')) == CONTROL.findall(target) or op == 253
                        stats['text_slots'] += 1
                stats['verified_instructions'] += 1
            assert not pending
            stats['changed_scripts'] += old_bytes != new_bytes
        for p in sorted((Path(tmp) / 'omake').glob('*.dat')):
            payload = p.read_bytes()
            proof = report['scripts']['extras'][p.name]
            assert sha(payload) == proof['output_sha256'] and sha((source / 'omake' / p.name).read_bytes()) == proof['source_sha256']
            actual = decode(payload, extension).split('\r\n\r\n')
            actual[-1] = actual[-1].removesuffix('\r\n')
            expected_paras = (work / 'extra_ready' / p.name).read_bytes().decode('utf-8').split('\r\n\r\n')
            expected_paras[-1] = expected_paras[-1].removesuffix('\r\n')
            assert [''.join(p.split('\r\n')) for p in actual] == expected_paras
            assert len(actual) == proof['paragraphs']
            stats['extra_paragraphs'] += len(actual)
        old_fonts = arc(source, 'FONTDATA')
        fonts = arc(Path(tmp), 'FONTDATA')
        assert list(old_fonts) == list(fonts)
        assert old_fonts['UNICODE_SJIS'] == fonts['UNICODE_SJIS']
        mapping = Mapping((work / 'main.flat').read_bytes())
        assert len(extension) == 918
        for face, cell in (('FONTMARU', 60), ('FONTMIN', 48)):
            assert sha(fonts[face]) == report['fonts']['font_assets'][face]['sha256']
            image = Image.open(io.BytesIO(fonts[face]))
            original = Image.open(io.BytesIO(old_fonts[face]))
            assert image.size == original.size == (112 * cell, 64 * cell)
            for entry in extension:
                index = mapping.glyph(int(entry['code'], 16))
                assert index == entry['index']
                tile = image.crop(glyph_box(index, cell)).getchannel('A')
                assert tile.getextrema()[1] > 0 and tile.tobytes() != original.crop(glyph_box(index, cell)).getchannel('A').tobytes()
                stats['verified_extended_glyphs'] += 1
    assert stats['text_slots'] == sum((len(values) for values in expected.values()))
    assert stats['extra_paragraphs'] == 1768 and stats['verified_instructions'] == 224374
    result = dict(stats, zip_sha256=sha(out.read_bytes()), zip_bytes=out.stat().st_size, runtime_tested=False)
    (work / 'zip_verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Final Sorayume ZIP static readback PASS', result, flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('archive', type=Path)
    p.add_argument('--verify-only', action='store_true')
    a = p.parse_args()
    if not a.verify_only:
        combine(a.work, a.archive)
    verify(a.work, a.archive)
