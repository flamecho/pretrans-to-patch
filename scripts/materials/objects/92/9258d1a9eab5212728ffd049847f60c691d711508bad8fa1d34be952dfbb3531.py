# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Verified Naninovel/IL2CPP v31 profile for あと1％で運命の恋 v131072."""
import collections, hashlib, json, re, struct
from pathlib import Path
from .ukkari import Catalog, CONFIG_ROOT, commands, parameter, heroize, NAME
from .tokuso import target
from .love_legends import compact
MAIN_HASH = '2bb6d75f92141ebedfd393e58ebe70d2ed8af3301e0650a89a9400302c9ee48e'
META_HASH = 'd97a9f979e8c89625f8d61349b7dc7f66a5b25577b3ca512bd03e51a93c371f0'
RANGES = {'scriptJa': (25870496, 25962624), 'scriptEn': (25778832, 25870496), 'storyList': (26044576, 26101440), 'characters': (25570752, 25571808), 'openInfo': (25635984, 25778832), 'chapterJa': (25560560, 25565504), 'chapterEn': (25555392, 25560368), 'foreignSummary': (25565728, 25570720)}
CHARACTERS = [['竜道礼', '礼'], ['久世新也', '新也'], ['百千高嶺', '高嶺'], ['七種凌悟', '凌悟'], ['十坂晴真', '晴真'], ['数元有理', '有理']]
NO_AUTHOR = {'110201011', '110401011', '110501011', '110501041', '110501171', '110501201', '220301171'}
DISPLAY = {'CMsg', 'AddChoice'}
RETAIN = DISPLAY | {'Goto', 'Stop', 'CEnd', 'LabelScriptLine'}

def native(root):
    import capstone, lz4.block
    from capstone.arm64 import ARM64_OP_IMM, ARM64_OP_MEM, ARM64_OP_REG
    source = (root / 'exefs/main').read_bytes()
    data = (root / 'romfs/Data/Managed/Metadata/global-metadata.dat').read_bytes()
    if hashlib.sha256(source).hexdigest() != MAIN_HASH or hashlib.sha256(data).hexdigest() != META_HASH:
        raise ValueError('Native or metadata build changed; reassess constructor ranges')
    if source[:4] != b'NSO0' or struct.unpack_from('<II', data) != (4205910959, 31):
        raise ValueError('Native format changed')
    flat = bytearray()
    flags = struct.unpack_from('<I', source, 12)[0]
    for i in range(3):
        off, addr, size = struct.unpack_from('<III', source, 16 + i * 16)
        stored = struct.unpack_from('<I', source, 96 + i * 4)[0]
        raw = source[off:off + (stored if flags & 1 << i else size)]
        segment = lz4.block.decompress(raw, uncompressed_size=size) if flags & 1 << i else raw
        if len(segment) != size or len(flat) > addr:
            raise ValueError('Invalid NSO segment')
        if flags & 1 << i + 3 and hashlib.sha256(segment).digest() != source[160 + i * 32:192 + i * 32]:
            raise ValueError('NSO segment digest mismatch')
        flat.extend(b'\x00' * (addr - len(flat)))
        flat.extend(segment)
    pairs = [struct.unpack_from('<II', data, 8 + i * 8) for i in range(20)]
    offset, size = pairs[0]
    base, total = pairs[1]
    literals = []
    for pos in range(offset, offset + size, 8):
        length, index = struct.unpack_from('<II', data, pos)
        if index + length > total:
            raise ValueError('Metadata literal range')
        literals.append(data[base + index:base + index + length].decode('utf-8'))
    dis = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    dis.detail = True

    def loads(start, end):
        regs = {}
        result = []
        capacities = []
        previous = None
        for ins in dis.disasm(bytes(flat[start:end]), start):
            ops = ins.operands
            updates = {}
            if ins.mnemonic == 'adrp':
                updates[ops[0].reg] = ops[1].imm
            elif ins.mnemonic == 'mov' and ops[1].type == ARM64_OP_REG and (ops[1].reg in regs):
                updates[ops[0].reg] = regs[ops[1].reg]
            elif ins.mnemonic == 'add' and len(ops) == 3 and (ops[2].type == ARM64_OP_IMM) and (ops[1].reg in regs):
                updates[ops[0].reg] = regs[ops[1].reg] + ops[2].imm
            elif ins.mnemonic == 'ldr' and ops[1].type == ARM64_OP_MEM and ins.reg_name(ops[0].reg).startswith('x'):
                mem = ops[1].mem
                if mem.base in regs and (not mem.index):
                    addr = regs[mem.base] + mem.disp
                    if 0 <= addr <= len(flat) - 8:
                        value = struct.unpack_from('<Q', flat, addr)[0]
                        if value < 1 << 32 and value >> 29 == 5 and value & 1:
                            index = (value & 536870911) >> 1
                            if index >= len(literals):
                                raise ValueError('Invalid literal token')
                            result.append(literals[index])
                        else:
                            updates[ops[0].reg] = value
            if ins.mnemonic == 'bl' and ops[0].imm == 4049552 and previous and (previous.mnemonic == 'mov'):
                po = previous.operands
                if previous.reg_name(po[0].reg) == 'w1' and po[1].type == ARM64_OP_IMM:
                    capacities.append(po[1].imm)
            _, written = ins.regs_access()
            for r in written:
                regs.pop(r, None)
            if ins.mnemonic in {'bl', 'blr'}:
                regs = {r: v for r, v in regs.items() if ins.reg_name(r) in {f'x{i}' for i in range(19, 30)}}
            regs.update(updates)
            previous = ins
        return (result, capacities)
    tables = {}
    capacities = {}
    for name, (start, end) in RANGES.items():
        tables[name], capacities[name] = loads(start, end)
    if capacities['scriptJa'] != [2368] or capacities['scriptEn'] != [2368]:
        raise ValueError('Script constructor array capacity changed')
    getter = list(dis.disasm(bytes(flat[25623136:25623536]), 25623136))
    if not any((i.mnemonic == 'ldrsw' and i.op_str == 'x8, [x8, #0x28]' for i in getter)):
        raise ValueError('Chapter summary getter changed')
    tables['capacities'] = capacities
    return tables

def load(root):
    import UnityPy
    root = Path(root)
    manifest_raw = (root / 'romfs_manifest.json').read_bytes()
    manifest = json.loads(manifest_raw)
    if manifest['title_id'] != '0100E7402183E000' or manifest['version'] != 131072 or (not manifest['integrity'].startswith('PASS')):
        raise ValueError('Unexpected effective-resource manifest')
    nt = native(root)
    rom = root / 'romfs'
    catalog = Catalog(rom)
    ja = {p for p in catalog.ids if p.endswith('ja.nani')}
    en = {p for p in catalog.ids if p.endswith('en.nani')}
    others = {p for p in catalog.ids if p.endswith('.nani')} - ja - en
    if len(ja) != 592 or len(en) != 592 or others != {'Assets/Debug/sandbox.nani'}:
        raise ValueError('Unexpected script language inventory')
    table_paths = {CONFIG_ROOT + 'TextPrintersConfiguration.asset', CONFIG_ROOT + 'CustomVariablesConfiguration.asset', 'Assets/Static/BacklogCharaData.asset', 'Assets/Static/CharaIDs.asset'}
    paths = ja | table_paths
    scripts = {}
    tables = {}
    kinds = collections.Counter()
    other = collections.Counter()
    sources = []
    for index, bundle in enumerate(catalog.bundles(paths)):
        source = rom / 'Data/StreamingAssets/aa/Switch' / bundle
        raw = source.read_bytes()
        expected = manifest['exported']['Data/StreamingAssets/aa/Switch/' + bundle]['sha256']
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError('Exported bundle changed')
        sources.append((bundle, expected))
        env = UnityPy.load(raw)
        for path, obj in env.container.items():
            if path not in paths:
                continue
            tree = obj.read_typetree()
            if path in ja:
                name = tree['m_Name']
                if path.rsplit('/', 1)[-1] != name + '.nani' or name in scripts:
                    raise ValueError('Script identity mismatch')
                events = []
                visible = 0
                for line, kind, data in commands(tree):
                    kinds[kind] += 1
                    if kind in DISPLAY:
                        visible += 1
                    if kind in RETAIN:
                        events.append((line, kind, compact(data)))
                    else:
                        for field, p in data.items():
                            if not isinstance(p, dict) or not p.get('hasValue'):
                                continue
                            value = p.get('dynamicValue', {}).get('ValueText') or p.get('value', '')
                            if isinstance(value, str) and re.search('[ぁ-ヿ一-鿿]', value):
                                raise ValueError('Unclassified Japanese command field: ' + kind + '.' + field)
                        other[kind] += 1
                if visible != sum((r['type']['class'] in DISPLAY for r in tree['references']['RefIds'])):
                    raise ValueError('Unconsumed display reference')
                scripts[name] = {'path': path, 'events': events}
            else:
                if path in tables:
                    raise ValueError('Duplicate configuration')
                tables[path] = tree
        print('Read bundle', index + 1, flush=True)
    if {s['path'] for s in scripts.values()} | set(tables) != paths:
        raise ValueError('Typed resource coverage mismatch')
    return {'scripts': scripts, 'tables': tables, 'native': nt, 'counts': dict(kinds), 'other': dict(other), 'sources': sources, 'manifest_hash': hashlib.sha256(manifest_raw).hexdigest(), 'unity': '2022.3.54f1'}

def assemble(cache, hero):
    if not hero.strip() or any((ord(c) < 32 or c in '{}' for c in hero)):
        raise ValueError('Invalid protagonist replacement')
    tables = cache['tables']
    nt = cache['native']
    reg = nt['scriptJa']
    if len(reg) != 2369 or reg[0] != 'ssssi':
        raise ValueError('Script table shape changed')
    ordered = [reg[i:i + 4] for i in range(1, len(reg), 4)]
    ids = {r[0] for r in ordered}
    if len(ids) != 592 or {n[:-2] for n in cache['scripts']} != ids:
        raise ValueError('Registered script coverage mismatch')
    er = nt['scriptEn']
    if len(er) != 2369 or er[0] != 'ssssi' or er[1::4] != reg[1::4]:
        raise ValueError('English registration mismatch')
    for field in ('storyList', 'openInfo'):
        actual = {v for v in nt[field][1:] if re.fullmatch('\\d+[ab]?', v)}
        if actual != ids:
            raise ValueError('Story or continuation registration differs')
    chars = [d['NamesJa'] for d in tables['Assets/Static/BacklogCharaData.asset']['charaDatas']]
    if chars != CHARACTERS or tables['Assets/Static/CharaIDs.asset']['charaIDs'] != [1, 2, 3, 4, 5, 6]:
        raise ValueError('Foreign character table')
    if nt['characters'] != ['ss', '', '', '竜道 礼', 'Rei Rindoh', '久世 新也', 'Araya Kuze', '百千 高嶺', 'Takane Momochi', '七種 凌悟', 'Ryogo Saikusa', '十坂 晴真', 'Haruma Tosaka', '数元 有理', 'Yuri Kazumoto']:
        raise ValueError('Native character table changed')
    printers = tables[CONFIG_ROOT + 'TextPrintersConfiguration.asset']
    meta = printers['Metadata']
    dialogue = meta['metas'][meta['ids'].index('Dialogue')]
    config = {k: dialogue[k] for k in ('AutoReset', 'AutoWait', 'AutoLineBreak', 'AuthoredTemplate')}
    if printers['DefaultPrinterId'] != 'Dialogue' or config != {'AutoReset': 1, 'AutoWait': 1, 'AutoLineBreak': 0, 'AuthoredTemplate': ''}:
        raise ValueError('Unverified message configuration')
    if tables[CONFIG_ROOT + 'CustomVariablesConfiguration.asset']['PredefinedVariables']:
        raise ValueError('Custom variable initialization changed')
    aliases = {a for row in CHARACTERS for a in row}
    no_author = set()
    rows = []
    macros = collections.Counter()
    counts = collections.Counter()
    groups = collections.Counter()
    chapters = collections.Counter()
    anomalies = []
    for sid, volume, episode, extra in ordered:
        name = sid + 'ja'
        events = cache['scripts'][name]['events']
        authors = {parameter(d, 'AuthorId') for l, k, d in events if k == 'CMsg'}
        if not authors & aliases:
            no_author.add(sid)
            texts = [parameter(d, 'Text') for l, k, d in events if k == 'CMsg']
            if sid not in NO_AUTHOR or not any((any((a in text for a in aliases)) for text in texts)):
                raise ValueError('Unverified title identity in ' + name)
        labels = {d['labelText'] for l, k, d in events if k == 'LabelScriptLine'}
        if len(labels) != sum((k == 'LabelScriptLine' for l, k, d in events)):
            raise ValueError('Duplicate local label')
        choice_open = False
        group = 0
        for line, kind, data in events:
            if kind in DISPLAY:
                spot = data['playbackSpot']
                if spot['scriptName'] != name or spot['lineIndex'] != line or data['ConditionalExpression']['hasValue']:
                    raise ValueError('Changed display source or condition')
                text = parameter(data, 'Text' if kind == 'CMsg' else 'ChoiceSummary')
                author = parameter(data, 'AuthorId') if kind == 'CMsg' else ''
                if not text.strip():
                    raise ValueError('Unexpected blank visible text')
                if kind == 'CMsg':
                    for f in ('PrinterId', 'ResetPrinter', 'DefaultPrinter', 'WaitForInput', 'LineBreaks'):
                        if data[f]['hasValue']:
                            raise ValueError('Changed display override')
                    counts['messages'] += 1
                    counts['authored_messages'] += bool(author)
                else:
                    external, label = target(data, 'GotoPath')
                    if external or label not in labels:
                        raise ValueError('Invalid choice target')
                    if not choice_open:
                        group += 1
                        choice_open = True
                    groups[name, group] += 1
                    counts['choices'] += 1
                macros.update(NAME.findall(text + author))
                value = heroize(author, hero) + heroize(text, hero)
                if any((ord(c) < 32 or 57344 <= ord(c) <= 63743 or c == '�' for c in value)):
                    raise ValueError('Unresolved output character')
                rows.append({'output_line': len(rows) + 1, 'script': name, 'source_line': line, 'kind': kind, 'text': value, 'source_text': text, 'source_author': author})
                chapters[volume] += 1
            elif kind == 'Goto':
                external, label = target(data, 'Path')
                if external or label not in labels:
                    raise ValueError('Invalid jump target')
            elif kind == 'Stop':
                choice_open = False
        if choice_open:
            raise ValueError('Unclosed choice group')
    if no_author != NO_AUTHOR:
        raise ValueError('Title identity exception set changed')
    chapter = nt['chapterJa']
    if chapter[0] != 'sis' or len(chapter) != 95 or set(chapter[1::2]) - ids:
        raise ValueError('Displayed chapter summary table changed')
    for sid, text in zip(chapter[1::2], chapter[2::2]):
        rows.append({'output_line': len(rows) + 1, 'script': 'StaticChapterJa', 'source_id': sid, 'kind': 'summary', 'text': heroize(text, hero), 'source_text': text, 'source_author': ''})
    if len(nt['foreignSummary']) != 96 or '医師' not in nt['foreignSummary'][0]:
        raise ValueError('Legacy summary profile changed')
    if counts['messages'] != cache['counts']['CMsg'] or counts['choices'] != cache['counts']['AddChoice']:
        raise ValueError('Display source accounting mismatch')
    if counts['messages'] + counts['choices'] + 47 != len(rows):
        raise ValueError('Output count mismatch')
    summary = {'japanese_scripts': 592, 'english_scripts_excluded': 592, 'debug_scripts_excluded': 1, **dict(counts), 'choice_groups': len(groups), 'choice_group_sizes': dict(collections.Counter(groups.values())), 'narrative_summaries': 47, 'legacy_foreign_summaries_excluded': 96, 'rows': len(rows), 'name_macros': dict(macros), 'hero': hero, 'multi_segment_pages': 0, 'dialogue_config': config, 'volumes': dict(chapters), 'source_commands': cache['counts'], 'source_display_records': counts['messages'] + counts['choices'], 'native_main_sha256': MAIN_HASH, 'metadata_sha256': META_HASH, 'unity': cache['unity'], 'unresolved': 0}
    return (rows, summary)
