"""全 CPK 条目扫描：寻找「字符表」特征（假名序列的各种编码形式）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_13c3dbffdb'))
import cpk
pats = {'sjis_be_ぁあぃい': bytes.fromhex('829f82a082a182a282a382a4'), 'sjis_le': bytes.fromhex('9f82a082a182a282a382a482'), 'sjis_be_あいうえお': bytes.fromhex('82a082a282a482a682a8'), 'sjis_le_あいうえお': bytes.fromhex('a082a282a482a682a882'), 'jis_be': bytes.fromhex('24212422242324242425'), 'jis_le': bytes.fromhex('212422242324242425'), 'euc_be': bytes.fromhex('a4a1a4a2a4a3a4a4a4a5'), 'euc_le': bytes.fromhex('a1a4a2a4a3a4a4a4a5a4'), 'uni_be': bytes.fromhex('30413042304330443045'), 'uni_le': bytes.fromhex('41304230433044304530'), 'code_lead81_inc': bytes.fromhex('818181828183818481858186'), 'kata_ション': bytes.fromhex('835b83588387835a83538367')}

def scan(raw, name):
    for k, p in pats.items():
        j = raw.find(p)
        if j >= 0:
            print('HIT %-18s %-22s @%s size=%d' % (k, name, hex(j), len(raw)), flush=True)
for src in [_ptp_config.value('input_8c0efe9311'), _ptp_config.value('input_45ee4aa189')]:
    c = cpk.CPK(src)
    print('=== scan', src, len(c.entries), flush=True)
    for e in c.entries:
        if not e['name']:
            continue
        try:
            raw = c.raw(e)
        except Exception:
            continue
        scan(raw, e['name'])
print('DONE', flush=True)
