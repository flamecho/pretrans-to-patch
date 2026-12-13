raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80e860080d as _ptp_config
import sys, json, re, zipfile, hashlib, struct, math, shutil, bisect
from pathlib import Path
from collections import Counter, defaultdict
W = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding='utf-8')
sys.path[:0] = [str(W / 'pydeps'), str(W.parent), _ptp_config.value('input_317e1b2cb9'), _ptp_config.value('input_70332e350a'), _ptp_config.value('input_d6037b870a')]
import build_revision as b
from bws_repair_stcm import rewrite, literals
from bws_stcm_rewrite import layout
from build_bws_patch import repack
from bwolves_extract import find_breaks
from cpk import CPK
from PIL import Image, ImageDraw, ImageFont
BASE = b.PATCH_DIR / '[NS-JP]BLACK WOLVES SAGA -Weiβ und Schwarz-_v1.0.2_简体中文字体与简体字修订_20261204.zip'
OUT = b.PATCH_DIR / '[NS-JP]BLACK WOLVES SAGA -Weiβ und Schwarz-_v1.0.3_简体中文软换行修订_20261204.zip'
REPORT = Path(_ptp_config.value('input_ff6bc66ec1'))
SHA = lambda x: hashlib.sha256(x).hexdigest()

def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def preview(font, ledger):
    examples = [('SCRIPT_fd/100.DAT', 427), ('SCRIPT/101.DAT', 217), ('SCRIPT/102.DAT', 355)]
    canvas = Image.new('RGB', (1664, 750 * len(examples)), (31, 33, 37))
    draw = ImageDraw.Draw(canvas)
    face = ImageFont.truetype(str(b.SYS_FONT), 27)

    def glyph(c):
        width, height, packed = font.glyphs[font.mapping[b.utf8key(c)]]
        stride = (width + 7) // 8 * 8
        pitch = stride // 2
        alphas = [font.prefix[8 + 4 * i + 3] for i in range(16)] if font.prefix else [i * 17 for i in range(16)]
        im = Image.new('L', (width, height))
        px = im.load()
        for y in range(height):
            for x in range(width):
                v = packed[y * pitch + x // 2]
                px[x, y] = alphas[v >> 4 if x % 2 == 0 else v & 15]
        return im.resize((round(width * 56 / 37), 56), Image.Resampling.LANCZOS)
    for i, (member, ident) in enumerate(examples):
        r = next((x for x in ledger if x['member'] == member and x['id'] == ident))
        top = i * 750
        draw.text((16, top + 8), f'{member} / ID {ident}  实际字库静态示意，非游戏截图', font=face, fill='white')
        for j, (label, text) in enumerate((('修订前', r['text']), ('修订后', r['after']))):
            y = top + 50 + j * 342
            draw.text((16, y), label, font=face, fill=(200, 200, 200))
            y += 35
            draw.rectangle((16, y, 1648, y + 286), fill=(7, 7, 9), outline=(100, 100, 100), width=1)
            for n, line in enumerate(text.split('#n')):
                x = 52.0
                gy = y + 35 + n * ((37 - 1.4) * 56 / 37)
                for c in b.MACRO.sub('', line):
                    mask = glyph(c)
                    canvas.paste((242, 242, 242), (round(x), round(gy)), mask)
                    x += b.glyph_width(font, c)
    canvas.save(REPORT / '实际字库软换行对照.png')

def main():
    assert not OUT.exists(), OUT
    assert SHA(BASE.read_bytes()) == '198631abf0c12021f54891e5637a3b63039217f1c96c50f83654385a318781bd'
    REPORT.mkdir(parents=True, exist_ok=True)
    plan = json.loads((W / 'wrap_plan.json').read_text(encoding='utf-8'))
    stats = json.loads((W / 'plan_stats.json').read_text(encoding='utf-8'))
    assert stats['failed'] == 0
    grouped = defaultdict(list)
    for r in plan:
        assert r['after'].replace('#n', '') == r['text'].replace('#n', '')
        grouped[r['member']].append(r)
    stage = W / 'release'
    stage.mkdir(exist_ok=True)
    data = CPK(str(W / 'baseline/DATA.cpk'))
    system = CPK(str(W / 'baseline/SYSTEM.cpk'))
    metrics = Counter()
    replacements = {}
    roundtrip = []
    try:
        font = b.read_uf(system.raw(next((e for e in system.entries if e['name'].endswith('msgfont.ffu')))))
        entries = b.read_entry_map(data)
        for member, changes in grouped.items():
            old = data.raw(entries[member])
            if member.endswith('/10.DAT'):
                edits = {(r['index'], 'definition'): r['after'] for r in changes}
                out, n = b.rewrite_glossary(old, edits)
                assert n == len(edits)
                undo, _ = b.rewrite_glossary(out, {(r['index'], 'definition'): r['text'] for r in changes})
                assert b.read_glossary(undo) == b.read_glossary(old)
                mask = bytearray(out)
                for r in changes:
                    at = 8 + r['index'] * 914 + 214
                    mask[at:at + 700] = old[at:at + 700]
                assert mask == old
            else:
                edits = {r['off'] + 56: (r['text'], r['after']) for r in changes}
                out, _ = rewrite(old, edits, set(), metrics)
                newlits = {(r['text'], r['pos']): r for r in literals(out)}
                back = {}
                oldcmds = list(layout(old)[1].items())
                newcmds = list(layout(out)[1].items())
                assert len(oldcmds) == len(newcmds)
                ordinal = {off: i for i, (off, _) in enumerate(oldcmds)}
                for r in changes:
                    newoff, command = newcmds[ordinal[r['off']]]
                    assert command[0] == 1210
                    assert struct.unpack_from('<I', out, newoff + 32)[0] == struct.unpack_from('<I', old, r['off'] + 32)[0]
                    back[newoff + 56] = (r['after'], r['text'])
                recovered, _ = rewrite(out, back, set(), Counter())
                assert recovered == old
            replacements[member] = out
            roundtrip.append(dict(member=member, source_sha256=SHA(old), target_sha256=SHA(out), records=len(changes), nontext_preserved=True))
        native = (W / 'main.flat').read_bytes()
        nso = (W.parent / 'build/source_exefs/exefs/main').read_bytes()
        assert native[2635163:2635163 + 8] == b'main_win'
        geometry = dict(window_width=1632, window_height=320, horizontal_margin=36, vertical_margin=40, usable_width=1560, usable_height=240, glyph_cell_height=37, rendered_cell_height=56, horizontal_spacing=5, vertical_spacing=-1.4, line_step=(37 - 1.4) * 56 / 37, geometry_rows=1 + math.floor((240 - 56) / ((37 - 1.4) * 56 / 37)), release_rows_limit=3, cjk_advance=(33 + 5) * 56 / 37, cjk_full_cells_per_line=27, review_trigger_characters=15, source_executable_sha256=SHA(nso), source_build_id=nso[64:96].hex(), runtime_tested=False, addresses={'default_rectangle': '0x91954..0x9197C (width0x660,height0x140)', 'main_win_insets': '0x72340..0x72374', 'spacing': '0x72378..0x7239C', 'line_step': '0x120C30..0x120CD8', 'glyph_scale': '0x121CA0..0x121CF0'}, name_measurement='原生宏保持；仅在测量视图展开默认姓名菲奥娜，自定义姓名未实测', scope='普通main_win默认几何；特殊演出/窗口覆盖仍需实机复测')
        assert geometry['geometry_rows'] == 4
        save(REPORT / '原生排版依据.json', geometry)
        inventory = json.loads((W / 'dialogue_inventory.json').read_text(encoding='utf-8'))
        edits = {(r['member'], r['id']): r['after'] for r in plan if r.get('field') is None}
        pages = defaultdict(list)
        cache = {}
        max_line = 0
        max_rows = 0
        starts = []
        for r in inventory:
            if re.search('[\\u3041-\\u3096\\u30a1-\\u30fa\\u30fd-\\u30ff]', r['text']) or r['text'] in ('＠', '<pb>'):
                continue
            member = r['member']
            out = edits.get((member, r['id']), r['text'])
            if member not in cache:
                commands = layout(data.raw(entries[member]))[1]
                cache[member] = [off for off, c in commands.items() if c[0] == 1211]
            page = bisect.bisect_right(cache[member], r['off'])
            pages[member, page].append((r['id'], out))
            for i, line in enumerate(out.split('#n')):
                width = b.line_width(line, font)
                assert width <= 1560 + 1e-06, (member, r['id'], line, width)
                max_line = max(max_line, width)
                if i and line and (line[0] in set('，。！？；：、」』）》】）…”’,.!?;:)]}')):
                    starts.append((member, r['id'], out))
        assert not starts, starts[:10]
        page_over = []
        for key, items in pages.items():
            count = sum((t.count('#n') + 1 for _, t in items))
            max_rows = max(max_rows, count)
            if count > 4:
                page_over.append((key, items, count))
        assert not page_over, page_over
        save(REPORT / '页界与容量审查.json', dict(pages=len(pages), maximum_visual_rows_per_native_page=max_rows, all_within_four_row_geometry=True, forbidden_continuation_starts=0, multiple_records=[dict(member=k[0], page_ordinal=k[1], records=v) for k, v in pages.items() if len(v) > 1]))
        repacked = repack(W / 'baseline/DATA.cpk', stage / 'DATA.cpk', replacements)
        shutil.copyfile(W / 'baseline/SYSTEM.cpk', stage / 'SYSTEM.cpk')
        payload = {b.PREFIX + leaf: (stage / leaf).read_bytes() for leaf in ('DATA.cpk', 'SYSTEM.cpk')}
        sources = {leaf: dict(bytes=(W.parent / 'build/source_romfs/romfs/CONTENTS' / leaf).stat().st_size, sha256=SHA((W.parent / 'build/source_romfs/romfs/CONTENTS' / leaf).read_bytes())) for leaf in ('DATA.cpk', 'SYSTEM.cpk')}
        report = dict(version='1.0.3', title_id=b.TARGET_ID, date='2026-12-04', baseline=dict(path=str(BASE), sha256=SHA(BASE.read_bytes())), runtime_tested=False, change_scope='仅修订中文对白及辞典释义中的#n软换行；正文、动态宏、命令、分支与翻页边界冻结', plan=stats, actual_changed_dialogue=sum((r.get('field') is None for r in plan)), actual_changed_glossary=sum((r.get('field') == 'definition' for r in plan)), cpk=repacked, reversible_rewrite=dict(metrics), geometry=geometry, font_assets_unchanged=True, system_cpk_unchanged=True, settings=dict(table='DATABASE/strOption.gstr', rows=62, translated_active_values=True, changes_this_revision=0, screenshot_help_key='IDS_OPTION_TEXT_SPEED_HELP', active_value='设置文字显示速度。', issue='截图帮助仍为日文的原因不能由静态包证明；当前成品引用值已为中文。源池保留旧日文是append-only写法，非活动译文。', image_labels='截图中的设置项目名、英文状态/页签与侧边标题来自GAME.cpk贴图；保留为已知未汉化图片，本版未更改，不宣称设置页完整汉化。'), translation_provenance='沿用v1.0.2已发行文本。本轮未补译。用户译库说明标注DeepSeek-V4.1-Flash机翻、未校对；字段rengong不代表人工译文。', database_license='CC BY-NC-ND 4.0，保留原说明与许可证；本地供用户审查，不作公开发布授权判断', supported_original_files=sources, payloads={n: dict(bytes=len(raw), sha256=SHA(raw)) for n, raw in payload.items()}, limitations=['未启动游戏/模拟器；静态验收不代表实机通过', '宽度使用默认动态姓名；自定义姓名及特殊窗口仍需实机复测', '设置贴图标签未汉化，设置页不能标记为完整汉化'])
        save(REPORT / '构建报告.json', report)
        save(REPORT / '变更成员与撤销证明.json', roundtrip)
        save(REPORT / '软换行修改台账.json', plan)
        preview(font, plan)
        for leaf in ('settings_inventory.json', 'overrides.json', 'reviewed_initial_fallbacks.json', 'fallback_review.json', 'short_review.json', 'database_说明.txt', 'database_LICENSE', 'plan_stats.json', 'native_geometry.txt'):
            if (W / leaf).exists():
                shutil.copyfile(W / leaf, REPORT / leaf)
        notes = _ptp_config.value('text_data_571b98475b')
        extra = _ptp_config.value('text_mapping_fe1c23a4ee')
        with zipfile.ZipFile(BASE) as z:
            for n in z.namelist():
                if n.startswith('字体许可/') or n == '字体来源与授权说明.md':
                    extra[n] = z.read(n)
        with zipfile.ZipFile(OUT, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for n, raw in {**payload, **extra}.items():
                z.writestr(n, raw)
        artifact = dict(path=str(OUT), bytes=OUT.stat().st_size, sha256=SHA(OUT.read_bytes()), runtime_tested=False, verification='pending independent readback')
        save(REPORT / '交付文件.json', artifact)
        print(json.dumps(artifact, ensure_ascii=False))
    finally:
        data.f.close()
        system.f.close()
if __name__ == '__main__':
    main()
