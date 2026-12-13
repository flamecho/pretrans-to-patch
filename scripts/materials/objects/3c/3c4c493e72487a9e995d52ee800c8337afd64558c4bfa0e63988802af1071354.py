raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import UnityPy
for label, p in [('SOURCE', _ptp_config.value('input_3535703304')), ('PATCH', _ptp_config.value('input_e624bbe862'))]:
    e = UnityPy.load(p)
    print('\n', label)
    for o in e.objects:
        if o.type.name != 'MonoBehaviour' or (o.peek_name() or '') != 'FOT-TsukuBMinPr6-D SDF':
            continue
        t = o.read_typetree()
        chars = {c['m_Unicode']: c for c in t['m_CharacterTable']}
        gs = {g['m_Index']: g for g in t['m_GlyphTable']}
        for cp in [19968, 30340, 19981, 26085, 20013, 22269, 128169, 32, 65, 97, 46, 12289, 12290, 8212, 8230]:
            c = chars.get(cp)
            if c:
                g = gs.get(c['m_GlyphIndex'])
                print(hex(cp), 'gidx', c['m_GlyphIndex'], 'rect', g['m_GlyphRect'], 'metrics', g['m_Metrics'])
        break
