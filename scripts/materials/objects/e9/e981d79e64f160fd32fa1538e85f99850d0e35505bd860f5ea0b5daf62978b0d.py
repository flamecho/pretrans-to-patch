"""Reopen the final ZIP and independently audit its actual native payload."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import collections
import hashlib
import io
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path
W = Path(__file__).resolve().parent
sys.path.insert(0, str(W / 'pydeps'))
sys.path.insert(0, _ptp_config.value('input_141b02e489'))
from fontTools.ttLib import TTFont
from verify_patch_zip import verify as verify_zip
from cpk_stream_repack import CPK, verify as verify_cpk, file_sha
from verify_native import verify as verify_native
from build_scripts import verify_member, BEGIN, END
from build_ledger import source_text, TOKEN
from inventory_text import tokenize, call_strings
from translation_definitions import NAMES
from preview_fonts import render, OUT
from PIL import Image
from layout_text import measure, CONFIG
from surface_metrics import config_for

def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8')

def main():
    identity = json.loads((W / 'release_identity.json').read_text('utf8'))
    archive = Path(identity['path'])
    assert file_sha(archive) == identity['sha256']
    generic = verify_zip(archive, 'manifest.json', [])
    expected = {'rePatch/PCSG00745/data.cpk', 'rePatch/PCSG00745/eboot.bin', 'rePatch/PCSG00745/zhfont.otf'}
    readback = W / 'package_readback'
    readback.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        manifest = json.loads(z.read('manifest.json'))
        assert set(manifest['runtime_file_whitelist']) == expected
        assert {n for n in z.namelist() if n.startswith('rePatch/')} == expected
        assert not manifest['runtime_tested'] and (not manifest['bootability_verified'])
        for name in expected:
            p = readback / Path(name).name
            assert not p.exists(), p
            with z.open(name) as a, p.open('xb') as b:
                shutil.copyfileobj(a, b, 8 * 1024 * 1024)
    scripts = json.loads((W / 'script_report.json').read_text('utf8'))
    replacements = {r['member']: W / 'translated' / r['member'] for r in scripts['changes']}
    cpk = verify_cpk(W / 'dec/data.cpk', readback / 'data.cpk', replacements)
    ledger = json.loads((W / 'translation_ledger_frozen.json').read_text('utf8'))
    layout = {r['key']: r for r in json.loads((W / 'layout_records.json').read_text('utf8'))}
    assert len(ledger) == len(layout) == 25199
    for row in layout.values():
        assert not re.search('[A-Za-z] *\\n *[A-Za-z]', row['text']), (row['key'], row['text'])
    bonus_template = next((layout[r['key']]['text'] for r in ledger if r['source'].startswith('BONUS STORY %03d')))
    dynamic_checks = 0
    for r in ledger:
        if r['category'] == 'bonus_title' and (not r['source'].startswith('BONUS STORY %03d')):
            expanded = bonus_template.replace('%03d', '025').replace('%s', layout[r['key']]['text'])
            (size, width, rows), evidence = config_for(r, CONFIG)
            assert len(expanded.splitlines()) <= 3
            assert all((measure(s, size, True) <= width for s in expanded.splitlines())), (r['key'], expanded, width)
            dynamic_checks += 1
        if r['source_display'] == '%s %sでよろしいですか？':
            expanded = layout[r['key']]['text'].replace('%s', '汉' * 5)
            (size, width, rows), evidence = config_for(r, CONFIG)
            assert len(expanded.splitlines()) <= rows
            assert all((measure(s, size, True) <= width for s in expanded.splitlines()))
            dynamic_checks += 1
    assert dynamic_checks == 26, dynamic_checks
    stable = json.dumps(ledger, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf8')
    assert hashlib.sha256(stable).hexdigest() == json.loads((W / 'translation_summary.json').read_text('utf8'))['frozen_sha256']
    by_member = collections.defaultdict(list)
    for r in ledger:
        by_member[r['member']].append(r)
    a = CPK(str(readback / 'data.cpk'))
    strings = 0
    read_records = 0
    calls_before = collections.Counter()
    calls_after = collections.Counter()
    residual = []
    callnames = {'Msg', 'stMsg', 'MsgSelect'}
    for entry in a.entries:
        member = entry['name']
        if not member.endswith('.lua'):
            continue
        raw = a.raw(entry)
        p = W / 'source' / member
        if member not in replacements:
            assert raw == p.read_bytes()
            continue
        text = raw.decode('utf-8-sig')
        original = source_text(p)
        read_records += verify_member(original, text, member, by_member[member], layout)
        for content, counter in [(original, calls_before), (text, calls_after)]:
            ts = list(tokenize(content))
            for i, t in enumerate(ts[:-1]):
                if t['kind'] == 'id' and t['value'] in callnames and (ts[i + 1]['value'] == '('):
                    if not i or ts[i - 1]['value'] != 'function':
                        counter[t['value']] += 1
        for t in tokenize(text):
            if t['kind'] != 'str':
                continue
            strings += 1
            if re.search('[\u3040-ヿ]', t['value']) and t['value'] not in NAMES and (t['value'] != '主人公名前'):
                residual.append(dict(member=member, value=t['value']))
        if member == 'script/function.lua':
            block = text[text.index(BEGIN):text.index(END) + len(END)]
            values = [t['value'] for t in tokenize(block) if t['kind'] == 'str']
            assert len(values) == 2 * len(NAMES)
            assert dict(zip(values[::2], values[1::2])) == NAMES
            assert re.search('function ZhDisplayName\\(name\\)\\s+return ZhNameLabels\\[name\\] or name\\s+end', block)
            assert text.index('name = ZhDisplayName(name);') < text.index('name = ReplaceCharName(name);')
        if member == 'script/omake_function.lua':
            assert text.index('local displayName = string.gsub(name , "主人公名前" , "@Vs01");') < text.index('name = string.gsub(name , "主人公名前" , mei);')
            assert 'OmakeVoicePlay(name);' in text and 'MsgName(displayName);' in text
    a.f.close()
    assert read_records == 25199 and (not residual), residual[:8]
    assert calls_before == calls_after, (calls_before, calls_after)
    native = verify_native(readback / 'eboot.bin')
    font = TTFont(readback / 'zhfont.otf')
    cm = font.getBestCmap()
    chars = set((W / 'font/required_final_characters.txt').read_text('utf8'))
    missing = [c for c in chars if ord(c) not in cm]
    assert not missing
    assert font['OS/2'].usWeightClass == 400
    assert font['name'].getDebugName(1) == 'SRXRev Chinese Serif'
    assert font['maxp'].numGlyphs < 65536
    glyph_count = font['maxp'].numGlyphs
    font.close()
    for size in (16, 18):
        pixels, _ = render(readback / 'zhfont.otf', size)
        approved = Image.open(OUT / f'regular_{size}pt_mask.png')
        assert pixels.size == approved.size and pixels.tobytes() == approved.tobytes()
    for custom in ['晶', '汉字姓名五', 'ヒロ', 'タクト']:
        raw = '主人公名前'.replace('主人公名前', '@Vs01')
        mapped = NAMES.get(raw, raw).replace('@Vs01', custom)
        assert mapped == custom
    test = W / 'deployment_check'
    app = test / 'ux0/app/PCSG00745'
    overlay = test / 'ux0/rePatch/PCSG00745'
    assert not test.exists()
    app.mkdir(parents=True)
    overlay.mkdir(parents=True)
    base = {'data.cpk': W / 'dec/data.cpk', 'eboot.bin': W / 'dec/eboot.bin'}
    for name, source in base.items():
        shutil.copyfile(source, app / name)
    before = {name: file_sha(app / name) for name in base}
    for name in ['data.cpk', 'eboot.bin', 'zhfont.otf']:
        shutil.copyfile(readback / name, overlay / name)
        assert file_sha(overlay / name) == file_sha(readback / name)
    assert before == {name: file_sha(app / name) for name in base}
    disabled = test / 'disabled_overlay/PCSG00745'
    disabled.parent.mkdir(parents=True)
    assert overlay.resolve().is_relative_to(test.resolve()) and disabled.resolve().is_relative_to(test.resolve())
    overlay.rename(disabled)
    assert not overlay.exists() and before == {name: file_sha(app / name) for name in base}
    result = dict(status='PASS_STATIC', archive=str(archive), archive_sha256=file_sha(archive), archive_bytes=archive.stat().st_size, zip=generic, resource=cpk, translated_records_read_back=read_records, lexical_strings_checked=strings, unexpected_japanese_display_literals=residual, native_message_call_counts=dict(calls_after), native_message_calls_unchanged=True, all_frozen_text_flattened_identical=True, all_control_tokens_identical=True, no_new_row_leading_punctuation=True, measured_layout_needs_review=0, latin_terms_not_split=True, font_required_characters=len(chars), font_missing_characters=[], font_cmap_characters=len(cm), font_glyphs=glyph_count, approved_preview_pixels_identical=True, custom_names_not_remapped=True, expanded_dynamic_ui_cases_checked=dynamic_checks, native=native, isolated_overlay_copy_and_disable_passed=True, base_files_unchanged=True, runtime_tested=False, bootability_verified=False, limits='Static readback and isolated file-copy test only; signed OS trophies unchanged, image text excluded, donor not fully proofread.')
    dump(W / 'final_verification.json', result)
    external = archive.with_suffix('.验收.json')
    dump(external, result)
    archive.with_suffix('.sha256.txt').write_text(result['archive_sha256'] + '  ' + archive.name + '\n', 'utf8')
    durable = Path(_ptp_config.value('input_12a5c64273'))
    dump(durable / '最终ZIP独立回读.json', result)
    dump(durable / '交付成品.json', dict(identity, final_zip_verified=True, verification_report=str(external)))
    print(json.dumps({k: result[k] for k in ['status', 'archive', 'archive_bytes', 'archive_sha256', 'translated_records_read_back', 'font_required_characters', 'runtime_tested', 'bootability_verified']}, ensure_ascii=False))
if __name__ == '__main__':
    main()
