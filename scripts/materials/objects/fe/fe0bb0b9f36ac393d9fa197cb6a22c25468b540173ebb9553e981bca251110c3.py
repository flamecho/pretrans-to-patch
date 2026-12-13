"""Align the exact native message and option spans, following the existing extraction rules."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2e42e111e8 as _ptp_config
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from cpk import CPK
from translation_donor import translation_table, norm
from senjou_names import translated_name, width_constrained_name
from senjou_static import CHAPTER_TRANSLATIONS, SYSTEM_TRANSLATIONS
import enbu_extract as enbu

def frames(blob):
    nodes = enbu.scan(blob)
    lines = []
    box = []
    skip = False
    names = []
    chapters = []
    for ix, node in enumerate(nodes):
        off, kind, k, end, text = node
        if kind == enbu.NAME and text.strip():
            names.append(node)
        if kind == enbu.CHAP:
            chapters.append(node)
        if kind == enbu.BODY:
            skip = bool(enbu.DEBUG.search(text))
            box.append(node)
            if blob[end:end + 16] == enbu.TERM:
                lines.append(('B', box))
                box = []
            else:
                nxt = nodes[ix + 1] if ix + 1 < len(nodes) else None
                if not (nxt and nxt[1] == enbu.BODY and (nxt[0] - end == 4)):
                    lines.append(('B', box))
                    box = []
            continue
        if box:
            lines.append(('B', box))
            box = []
        if text == 'select':
            group = []
            j = ix - 1
            while j >= 0:
                candidate = nodes[j]
                p, typ, kk, e, t = candidate
                if typ in (enbu.BODY, enbu.NAME) or off - p > 4096:
                    break
                if kk == 3:
                    group.append(candidate)
                j -= 1
            group.reverse()
            if group and (not skip) and all((enbu.JP.search(row[4]) and (not enbu.OPT_DBG.search(row[4])) for row in group)):
                lines.extend((('O', [row]) for row in group))
    if box:
        lines.append(('B', box))
    valid = []
    for kind, rows in lines:
        segments = [enbu.clean(row[4]) for row in rows]
        segments = [s for s in segments if s]
        if not segments or any((enbu.DEBUG.search(s) for s in segments)):
            continue
        valid.append((kind, rows, ''.join(segments)))
    return (valid, names, chapters)

def audit(work, db):
    exact, normalized = translation_table(db)
    totals = Counter()
    missing = []
    missing_names = []
    out = []
    name_rows = []
    seen_name_sources = set()

    class Cache:
        entries = json.loads((work / 'reports/game_cpk_inventory.json').read_text('utf-8'))

        def raw(self, entry):
            return (work / 'original_members/GAME' / entry['name']).read_bytes()

        class NoClose:

            def close(self):
                pass
        f = NoClose()
    archive = Cache()
    try:
        entries = [e for e in archive.entries if e['dir'] == 'script']
        assert len(entries) == 720
        for entry in entries:
            blob = archive.raw(entry)
            assert len(blob) == entry['ExtractSize']
            if not blob.startswith(b'STCM2L'):
                totals['non_STCM_members'] += 1
                continue
            path = work / 'scripts' / entry['file']
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(blob)
            text, names, chapters = frames(blob)
            rendered = []
            leading_notices = True
            for kind, _, source in text:
                if leading_notices and kind == 'B' and (source in SYSTEM_TRANSLATIONS):
                    continue
                leading_notices = False
                rendered.append(source)
            assert rendered == enbu.render(enbu.extract(path))
            totals['scripts'] += 1
            for kind, nodes, source in text:
                result = exact.get(source, set())
                matched = 'exact' if result else 'normalized'
                result = result or normalized.get(norm(source), set())
                translation = next(iter(result)) if len(result) == 1 else None
                translation_source = 'sqlite.artificialtrans.rengong' if translation else None
                category = 'story'
                if kind == 'B' and source in SYSTEM_TRANSLATIONS:
                    translation = SYSTEM_TRANSLATIONS[source]
                    translation_source = 'manual.system_notice'
                    category = 'system_notice'
                row = {'file': entry['name'], 'kind': kind, 'category': category, 'source': source, 'records': nodes, 'translation': translation, 'translation_source': translation_source}
                if not translation:
                    missing.append(dict(row, candidates=sorted(result)))
                elif category == 'system_notice':
                    totals['manual_system_notices'] += 1
                else:
                    totals[matched] += 1
                totals['body' if kind == 'B' else 'choice'] += 1
                totals['system_notice_groups' if category == 'system_notice' else 'story_groups'] += 1
                raw = ''.join((n[4] for n in nodes))
                if '#Name[' in raw:
                    totals['dynamic_name'] += 1
                if len(nodes) > 1:
                    totals['multi_record_boxes'] += 1
                out.append(row)
            for node in chapters:
                source = node[4]
                translation = CHAPTER_TRANSLATIONS.get(source)
                row = {'file': entry['name'], 'kind': 'C', 'category': 'chapter', 'source': source, 'translation': translation, 'translation_source': 'manual.chapter_index', 'records': [node]}
                if not translation:
                    missing.append(dict(row, candidates=[]))
                else:
                    totals['chapter_index_groups'] += 1
                    totals['manual_chapter_index'] += 1
                out.append(row)
            for node in names:
                off, kind, k, end, source = node
                lookup_source = source.strip()
                if enbu.RE_NAME.fullmatch(lookup_source):
                    totals['dynamic_name_records'] += 1
                    continue
                candidates = exact.get(lookup_source, set()) or normalized.get(norm(lookup_source), set())
                constrained = width_constrained_name(lookup_source)
                if constrained:
                    translation = constrained
                    translation_source = 'manual.width_constrained'
                elif len(candidates) == 1:
                    translation = next(iter(candidates))
                    translation_source = 'sqlite.artificialtrans.rengong'
                else:
                    translation = translated_name(lookup_source)
                    translation_source = 'manual.contextual'
                row = {'file': entry['name'], 'kind': 'N', 'source': source, 'translation': translation, 'translation_source': translation_source, 'records': [node]}
                if not translation:
                    missing_names.append(dict(row, candidates=sorted(candidates)))
                    continue
                name_rows.append(row)
                totals['translated_name_records'] += 1
                totals['unique_name_sources'] += source not in seen_name_sources
                seen_name_sources.add(source)
                totals['sqlite_name_translations'] += translation_source.startswith('sqlite.')
                totals['manual_name_translations'] += translation_source.startswith('manual.')
    finally:
        archive.f.close()
    summary = {'counts': dict(totals), 'unmatched_count': len(missing), 'name_unmatched_count': len(missing_names), 'database_sha256': hashlib.sha256(db.read_bytes()).hexdigest()}
    (work / 'translation_audit.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'unmatched.json').write_text(json.dumps(missing, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with (work / 'aligned_rows.jsonl').open('w', encoding='utf-8') as f:
        for row in out:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    with (work / 'name_rows.jsonl').open('w', encoding='utf-8') as f:
        for row in name_rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    (work / 'name_unmatched.json').write_text(json.dumps(missing_names, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Senjou aligned source', summary, 'unmatched samples', missing[:6], flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--db', type=Path)
    a = p.parse_args()
    db = a.db
    if db is None:
        db, = Path(_ptp_config.value('input_0c56ce0870')).glob('*円舞曲*.zip')
    audit(a.work, db)
