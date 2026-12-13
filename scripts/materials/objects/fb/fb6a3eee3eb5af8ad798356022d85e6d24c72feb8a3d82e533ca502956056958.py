raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import json
import re
import UnityPy
ROOT = Path(__file__).resolve().parents[1]
rows = []

def inspect(path, game):
    env = UnityPy.load(str(path))
    objects = {o.path_id: o for o in env.objects}
    scripts = {}
    for o in env.objects:
        if o.type.name == 'MonoScript':
            d = o.read_typetree()
            scripts[o.path_id] = '.'.join(filter(None, [d.get('m_Namespace'), d.get('m_ClassName')]))
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            d = o.read_typetree()
        except Exception:
            raw = o.get_raw_data()
            for keyword in [b'TextPrintersConfiguration', b'TextPrinter', b'FontSize']:
                if keyword in raw:
                    rows.append({'game': game, 'file': path.name, 'id': o.path_id, 'unknown_raw_bytes': len(raw), 'keyword': keyword.decode(), 'raw_head': raw[:160].hex()})
            continue
        go = objects.get(d.get('m_GameObject', {}).get('m_PathID'))
        go_name = go.read_typetree().get('m_Name') if go else None
        script = scripts.get(d.get('m_Script', {}).get('m_PathID'), d.get('m_EditorClassIdentifier', ''))
        selected = False
        if game == 'Vinculum':
            selected = script in ['StoryMain', 'AdvRun', 'GameMain'] or go_name == 'MainText'
        elif any((k in script.lower() for k in ['textprinter', 'revealable', 'fontsize'])):
            selected = True
        elif any((k.lower() in ('fontsize', 'defaultfontsize', 'fontconfiguration') for k in d)):
            selected = True
        if selected:
            rows.append({'game': game, 'file': path.name, 'id': o.path_id, 'go': go_name, 'script': script, 'data': d})
inspect(ROOT / _ptp_config.value('input_4e82d05145'), 'Vinculum')
volonte = ROOT / _ptp_config.value('input_f28b35dd5b')
inspect(volonte / 'Data/resources.assets', 'Volonte')
inspect(next((volonte / 'Data/StreamingAssets/aa/Switch').glob('naninovel-textprinters_*')), 'Volonte')
out = ROOT / '解析报告/20261122_两作运行布局组件.json'
out.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
print(out, 'objects', len(rows))
for r in rows:
    data = r.get('data', {})
    print(r['game'], r['id'], r.get('go'), r.get('script'), {k: v for k, v in data.items() if re.search('font|size|overflow|wrap', k, re.I)})
