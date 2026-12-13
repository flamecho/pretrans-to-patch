"""Compare every typed Flower & Snow script string against the patched archives."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter, defaultdict
import re
from build_bws_patch import CPK
from ghp_stcm_rewrite import layout
from mouju_dialogue_reflow import current_positions, load_groups, text_field
from mouju_targets import MARK
from repair_mouju_display import NAMES, SOURCES, WORK, readjson, save
from stcm_typed_rewrite import u
BASE = WORK / 'repair_v0.2.4/readback'
AUDIT = WORK / 'full_text_audit'
IDEOGRAPH = re.compile('[\\u3400-\\u9fff\\uf900-\\ufaff]')
KANA = re.compile('[ぁ-ゖァ-ヺｦ-ﾟ]')

def key(entry):
    name, folder = (entry['name'], entry['dir'])
    return name if not folder or name.startswith(folder + '/') else folder + '/' + name

def fields(blob, owner, count):
    for index in range(count):
        field = u(blob, owner + 12 + 12 * index)
        if not 0 < field < 1073741824 or field + 16 > len(blob):
            continue
        if u(blob, field) != 0 or u(blob, field + 8) != 1:
            continue
        length = u(blob, field + 12)
        if not length or length != u(blob, field + 4) * 4 or field + 16 + length > len(blob):
            continue
        data = blob[field + 16:field + 16 + length]
        value, separator, tail = data.partition(b'\x00')
        if not separator or any(tail):
            continue
        try:
            yield (index, field, value.decode('utf-8'))
        except UnicodeDecodeError:
            continue

def commands_with_fields(original, current, additions):
    if additions or original != current:
        positions, _, commands = current_positions(original, current, additions)
    else:
        commands, _ = layout(original, u(original, 40))
        positions = {owner: owner for owner in commands}
    for owner, (opcode, count, _) in commands.items():
        slots = []
        for index, offset, source in fields(original, owner, count):
            target, value = text_field(current, positions[owner], index)
            slots.append((index, offset, source, target, value))
        if slots:
            yield (owner, positions[owner], opcode, count, slots)

def scan(baseline=BASE, output=AUDIT):
    _, insertions = load_groups(WORK, readjson(WORK / 'legacy/校验报告.json'))
    output.mkdir(parents=True, exist_ok=True)
    summary, open_rows = ({}, [])
    for archive in (*NAMES, 'GAME.cpk'):
        source = CPK(str(SOURCES / archive))
        patched = CPK(str(baseline / archive)) if (baseline / archive).exists() else source
        counts, shapes, other = (Counter(), defaultdict(Counter), Counter())
        try:
            current_entries = {key(entry): entry for entry in patched.entries}
            for entry in source.entries:
                file = key(entry)
                counts['members'] += 1
                if entry['dir'].lower() != 'script':
                    if entry['dir'].lower() in ('system', 'etc', 'memory') or archive == 'SYSTEM.cpk':
                        raw = source.raw(entry)
                        other[f"{entry['dir']} {raw[:8].hex()}"] += 1
                        if raw.startswith(b'STCM2L'):
                            raise ValueError((archive, file, 'unexpected STCM outside script folder'))
                    continue
                original = source.raw(entry)
                if not original.startswith(b'STCM2L'):
                    other[f"{entry['dir']} {original[:8].hex()}"] += 1
                    continue
                counts['stcm'] += 1
                current = patched.raw(current_entries[file])
                for owner, mapped, opcode, count, slots in commands_with_fields(original, current, insertions[archive, file]):
                    remaining = []
                    for index, offset, text, target, value in slots:
                        counts['typed_string_arguments'] += 1
                        clean = MARK.sub('', text)
                        if not IDEOGRAPH.search(clean) and (not KANA.search(clean)) and ('#Name[' not in text):
                            continue
                        counts['original_cjk_or_name_arguments'] += 1
                        shape = f"{('call' if 4096 <= opcode < 1073741824 else hex(opcode))}/{count}/{index}"
                        visible = MARK.sub('', value)
                        if KANA.search(visible):
                            state = 'kana'
                        elif clean and clean == visible and IDEOGRAPH.search(clean):
                            state = 'unchanged_ideograph'
                        elif clean == visible:
                            state = 'identical_control'
                        else:
                            state = 'localized'
                        shapes[shape][state] += 1
                        if state in ('kana', 'unchanged_ideograph'):
                            remaining.append(index)
                    if remaining:
                        open_rows.append(dict(archive=archive, file=file, address=hex(owner), mapped=hex(mapped), opcode=hex(opcode), count=count, remaining=remaining, slots=slots))
            summary[archive] = dict(counts=counts, shapes=dict(sorted(shapes.items())), other_formats=other)
        finally:
            if patched is not source:
                patched.f.close()
            source.f.close()
    save(output / ('source_to_v024.json' if baseline == BASE else 'source_to_patch.json'), summary)
    save(output / 'cjk_candidates.json', open_rows)
    return (summary, open_rows)
if __name__ == '__main__':
    scan()
