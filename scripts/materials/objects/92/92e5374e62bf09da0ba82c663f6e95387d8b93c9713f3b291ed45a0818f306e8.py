"""Extract verified Japanese CSR1.00 messages and choices from The Charming Empire v0."""
import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / '_lib'))
from spiral_csr import parse, clean_text, verify_flow

EXPECTED = {'adv001.CSR'} | {f'adv{r}{c:02}.CSR' for r in range(1, 6) for c in range(1, 17)}
NAMES = {
    0: '',
    1: '丹葉 桐己',
    2: '吉峯 螢',
    3: '世良 皇一朗',
    4: '渡川 景光',
    5: '天崎 奏嗣',
    10: '家庭教師',
    11: '料理人',
    12: '幹部１',
    13: '幹部２',
    14: '革命軍１',
    15: '革命軍たち',
    16: '兵',
    17: '兵１',
    18: '兵２',
    19: '兵３',
    20: '兵４',
    21: '通行人・男',
    22: '通行人・女',
    23: 'スリの銀次',
    24: '客Ａ',
    25: '客Ｂ',
    26: '客Ｃ',
    27: '客Ｄ',
    28: '男Ａ',
    29: '男Ｂ',
    30: '男Ｃ',
    31: '男１',
    32: '男２',
    33: '男３',
    34: '男４',
    35: '女Ａ',
    36: '女１',
    37: '男性客１',
    38: '男性客２',
    39: '女性客',
    40: '使用人頭',
    41: '女性使用人',
    42: '女性使用人１',
    43: '女性使用人２',
    44: '女性使用人３',
    45: '男性使用人',
    46: '男性使用人１',
    47: '男性使用人２',
    48: '射的の親父',
    49: '紳士１',
    50: '紳士２',
    51: '紳士３',
    52: '婦人１',
    53: '婦人２',
    54: '謎の男１',
    55: '謎の男２',
    56: '街の住人１',
    57: '街の住人２',
    58: '街の住人３',
    59: '街の住人４',
    60: '街の住人５',
    61: '街の住人６',
    62: '通りすがりの男１',
    63: '通りすがりの男２',
    64: '子供１',
    65: '職人',
    66: '医者',
    67: '世良の手紙',
    68: '給仕',
    69: '村長',
    70: '大臣',
    71: '山賊',
    72: '運転手',
    73: '店主',
    74: '婆や',
    75: '爺や',
    76: '古びた紙',
    77: '天崎奏嗣の手紙',
    78: '婆やの手紙',
    79: '爺やの手紙',
    80: 'おば様の手紙',
    81: '庭師',
    82: '仕立屋',
    83: '調理人１',
    84: '調理人２',
    85: '革命軍の長',
    86: '若い男Ａ',
    87: '若い男Ｂ',
    90: '香坂 天音',
    99: '？？？',
}

FINGERPRINTS = {
    'adv001.CSR': '83f3dabfd3740b82efa0df6572c7aa9741a34d6dba0dd15841cbd6cf9c707fe3',
    'adv101.CSR': '3a9ca4633944b04ee3fbc83e50779a71f03e66faccff5bef4bbf0bf6101a09f7',
    'adv102.CSR': 'df5c801a76800ebd1fb2c5921d2844892b243cc0dae24a88f960883c9b2d8577',
    'adv103.CSR': '16a66182ec53b58119bd9ac39fdf1b28fcedd99b87a50ee9b530f65638ea3581',
    'adv104.CSR': 'b3e16b3495aa12f43d339684c9bfa2febdea2f04003097f6c5493c864e4cb5be',
    'adv105.CSR': '2bf56418085f5565fb3a521eaacf2893680cba4ea4cf60d9a70d45f5a97a3c0d',
    'adv106.CSR': 'ccc4f12f34ef38e7d6a426c6b11232e2562dcc455bffb718982afd6e17e29d71',
    'adv107.CSR': '4c1266c5b6c88310f74e3d85cf3c8bf12cee4289083f1b26a8015bfb6d64d0dc',
    'adv108.CSR': '76f43b530e1990ac9ff62af6d9a7cd5debd489770074943c44b32dad0420a085',
    'adv109.CSR': '1857f469dfa31c8414c0ad53d149405ec58e9e9d1d5a057cb8ff910da10fd252',
    'adv110.CSR': '55c72ed50e344c66ec38c1add1db5ffb19ea34d89dbc50f0f46d95ca6ef46817',
    'adv111.CSR': 'a0c6c9492f39486ce3dfaec63687f8f8bf317029580101d8b1caddfa435eee34',
    'adv112.CSR': 'e8e02ecf849d8877db837e60cfed6be37c8c57e3f841653046291963a6f66152',
    'adv113.CSR': '1237c34769ee471ca62c518e3734fe34687e3f96ce18cb93a79cfe16eb8ab7c8',
    'adv114.CSR': '6e8deaba6dd4c8c4701c62ac82998aafa24cc6c00d476f2769f9154680d34195',
    'adv115.CSR': '469ae57571cca197070d15f91afe74bf2ede679a975066c885c1398c7bba2ae8',
    'adv116.CSR': 'c9333cd43805d486c94d8d5bc103e5739cdd90fe06834083fa2128382ea8a650',
    'adv201.CSR': '45980803a5517c679ec7834ec89f950c55952312bffd7706b9189c4da2c19cd4',
    'adv202.CSR': 'e1d3ad109c70b9bb907a6142d864f47ec54e97dd3b7c8cea887a94fbd4d39e4d',
    'adv203.CSR': '4dfa92bedd10078d61d6b536d71f2f13f91d5febcceaa393caf1ff266dc01d39',
    'adv204.CSR': '071dccfa680411017d8511b8e4e879f238d5f50593621a479dbfb76651d5e645',
    'adv205.CSR': '5f6e24be0fa982bb57f9f46d2398a529d3ed8a8009e3d1560d779ae227579240',
    'adv206.CSR': 'aef72778151781c9f0055aa4145b5c548340fbe9d279cdec5570e2a13449b7b1',
    'adv207.CSR': 'a4fc80e68b79c62e9ed2cf7533a1e730bbef988df057bd06a4582db48d208954',
    'adv208.CSR': '37bb8ff865d5092c31e734458aa7c16d1d6e0ab1b0e3473437f95bf45c62ed52',
    'adv209.CSR': '1ec0088825b75f01e8a2bce91f7208b4dccd4e799d9de4925b7136a1f95122f1',
    'adv210.CSR': '1c804d0e1a1471f2e65a72714c07c4b2d31182c6dad15ff82988e2d0a8ebb544',
    'adv211.CSR': 'c1fa7abf411c151e64073a5f89ddc2ff2ccbe57938c06829d62e6d9f35c17f62',
    'adv212.CSR': '3fc20cb209b90ae30c0689a503c8112be7f5750be9d3dd184a73a7fcb5c0be1a',
    'adv213.CSR': '6905557979809f51197c20c8e53e1c11c3316c96b1b29234b364dd8f59fbf591',
    'adv214.CSR': '21ff14efb4c9f4794f95209bea6445392f8271c3e017b7da78bb63f347a2c344',
    'adv215.CSR': '05a43d682db98e5320b932c9c8c98debf1b781b67b75ead55e862894656490c7',
    'adv216.CSR': 'c887574f2ff91b19f8aa72842b583bef4c1287c376e76ca4b4d52ecfdf4a4e03',
    'adv301.CSR': '5faa3be164bc4657a8e5c2bd1e4de71901438aede8b89db7f851f682e1567ed8',
    'adv302.CSR': 'fd925750d767c73ae28de82fa8f096bd00abae06d209f33e62f4f03376b86cf6',
    'adv303.CSR': 'd1e7ac4d5ba618cf9a9edeb18bde3b13d09edfd51ba9a28895e1b88dfa28b438',
    'adv304.CSR': 'f6d1af376c2575bb89f9266eae90641ecd1b58d325c7a07fe39a108296704d05',
    'adv305.CSR': '1de584f5d78f8d48a4f74eab7506ed316512dbb34893d6a935ed63dd4cd8aa14',
    'adv306.CSR': 'ada11842bb4043dd1ebc95ec9a00029985b13e9a977a937da0964bca1eeba7da',
    'adv307.CSR': '9f5bf0d0adab649d80cf2e049010f4f83ad4f124a932110eb9f5088e1067a064',
    'adv308.CSR': 'a79947826fcea0600fbe013cc3ff1cfbb3f26735470e795b6e8f0b0cdf9db984',
    'adv309.CSR': 'fbea520c2a0c1967236292fbd1810f11c9bf66aaf5c55433415e88dd6a1f542c',
    'adv310.CSR': '923ca80bee99c16086ee13c71446b8a67d26f8d73c77467afe06a2fabc532790',
    'adv311.CSR': '70cf59ae49cf2ed1f4a05d9194181c4efde6103f4876a64ff725f079a5574093',
    'adv312.CSR': '8cff33718aa5eb99422cee3e5ed810dbdbe447d9d39227ad7445d7980a3c6ea7',
    'adv313.CSR': '0251ff05e434788ebd2ebedf51b8f476758b51dec1609b15fce62e3d5ad76c3a',
    'adv314.CSR': '3ab4749008a614ab9315f0119a4d063111f3166bc99aaa504d88998e5aab8746',
    'adv315.CSR': 'd3702a0fcf33761e444b94d8ee7daf298f174f434b308b290bf341a9f1d12bab',
    'adv316.CSR': '13ef9b6ba620724b26c68c43c16853945cdbb8410394fdcf49f11700cd8e0863',
    'adv401.CSR': '48e213abe866d6fd805c9c281a3047c9556de3a1fad64857c97cdcf517137177',
    'adv402.CSR': '8a5f2112f99381a507a05d0629f674479238b136eecc4227afbd68cbaa0dc802',
    'adv403.CSR': '2809aacbf95c891c65228b2bd7f43803cad6adf0c835e02dd49ee13c7c3d5e23',
    'adv404.CSR': '7dd5a1781e88ea8b3e14863acc24783442dc056cbbe3eb1f7ba36e7368237ef1',
    'adv405.CSR': '1ee5aae1e6aa6db38ee59fa4d30f4cdae4f748caa4bddef67f5e938b530b4994',
    'adv406.CSR': '0325362475686c5bd53fa66f8982cdf4855750b028a804fe35680a5dafd19b1f',
    'adv407.CSR': '63413e2235704f0c189ec830e2e8fb9e516583006cddeac6d6802f59a797d63f',
    'adv408.CSR': 'f8f732b6899f1bf1ee0cedbba19b94d84e4179a672fe9aa20c8bc636741bca35',
    'adv409.CSR': '2d5a26ec02fcb0d5995974b3854f61cae8a1393bf5b7ecaf3d9315d304f14a2c',
    'adv410.CSR': '3ecdf6b34fb3f517ab067b615285966a576ff970ea24d50b2ccbd0f7b9db48cc',
    'adv411.CSR': 'a21462d103872a145e9037373479c42d38c7b583ef9fee7dc59ff91597bbc281',
    'adv412.CSR': '2eebe85b2266222699c499cffe162ae7475a32f9d841ee1a086d227409773933',
    'adv413.CSR': '18896cb8fd3d897d8ebbaad126fc2676a76780f546bfcc348eb9aa6212332368',
    'adv414.CSR': '15377a147abfe28cecb86d9db34017a3e22117cab5e12ee146e1d35d7b1f785f',
    'adv415.CSR': '2ac6c93c8c5b49bb1e52299e1311651376df5cd84876da570bafab02d7cb67df',
    'adv416.CSR': 'fc4a1f12bae3e7a598dae2bdfacb3497124f4492fbcf81d95928b7f14eeef441',
    'adv501.CSR': '034205a751232517c935bdd215cf9dd750a8055f8f24807f235e4bf4a5e57b25',
    'adv502.CSR': '9bb946e786723bd3696f53b2d88a57fa087257957a32b12a1d59231312189e00',
    'adv503.CSR': 'bdda749db3f83489f34c1005560b1c1388690aa4557b0d634f4851ec898becd3',
    'adv504.CSR': 'ce4f953577e2bf28f663c850bc5175b812ae802b544ad58ebda8e0d1bc7ccf87',
    'adv505.CSR': '88fad43e7c86cae6f7651d7273dd2bb085f74414dac4afd063f9a5e7e178f20c',
    'adv506.CSR': '36de31ddd382f600924c16a5479ba7e9a7d1553e630125ad33779fca5bd96c18',
    'adv507.CSR': '9efbf4691d7a70d464120cad631a7781e05f9b4e81301a61a7b90a9b192c0fdd',
    'adv508.CSR': '3691f338a3b06a14c1cb1983efa4499d68b091c12f9e5824ea64b952472bcb51',
    'adv509.CSR': '4f58ed6d37d63788f61fde391dd2a68513377751ae402a416fdfd5524572074f',
    'adv510.CSR': '55a6b7088e508aa2a8c1cff83cdb7a48a55ec3a2dc1fcdeb084e16adb2a77cb5',
    'adv511.CSR': '6fa9759ad588a13ae4f39450334b204688101da06c0aaca0304f8dd898ec70f7',
    'adv512.CSR': 'c570abe6f2ba82ca937792b4e9a1b541d6ec9290ef1503ec0d1122dee9f78c7c',
    'adv513.CSR': 'da776a2f26febb6d92e7ef2d1190ad23f794ca5316deb07e09c3572a58bf1ad5',
    'adv514.CSR': '69e295b94646e63a7719eab9d59ee388f969dc8905bc86729f9935d95e65588b',
    'adv515.CSR': 'e34442971f0667fa070accf98706b29c58954b25e603b769a3c07101ed8e6b6c',
    'adv516.CSR': '12d7fb210e56a6cd9ebc41c727f9c9dc4c38bf53ddc5b889a61a7a4e3256ccc4',
}



def extract(resources, out, audit=None):
    sources = {p.name: p for p in (resources / 'csr').glob('*.CSR') if '_en' not in p.name}
    if set(sources) != EXPECTED:
        raise ValueError('unexpected Japanese scenario inventory')
    counts = collections.Counter()
    files = {}
    rows = []
    for filename, path in sorted(sources.items()):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != FINGERPRINTS[filename]:
            raise ValueError(f'{filename}: not the verified build')
        records, labels = parse(raw)
        flow = verify_flow(records)
        current = None
        file_counts = collections.Counter()
        for rec in records:
            op = tuple(rec['op'])
            counts['commands'] += 1
            if op == (6, 0):
                current = rec['name_id']
                if current not in NAMES:
                    raise ValueError('unverified visible name ID')
                counts['name_commands'] += 1
            elif op in {(6, 1), (6, 3)}:
                if current is None:
                    raise ValueError('message without name state')
                text = clean_text(rec['text'])
                if not text:
                    raise ValueError('empty body record')
                name = NAMES[current]
                # NameText is visible. getText adds speech/thought delimiters for named messages.
                left, right = ('（', '）') if op == (6, 3) else ('「', '」')
                rendered = name + left + text + right if name else text
                rows.append({'line': len(rows)+1, 'source': filename, 'offset': rec['offset'],
                             'kind': 'body', 'name_id': current, 'name': name, 'text': rendered,
                             'soft_breaks': rec['text'].count('\x01')})
                counts['body'] += 1
                counts['thought' if op == (6, 3) else 'normal_body'] += 1
                counts['named_body' if name else 'narration'] += 1
                file_counts['body'] += 1
            elif op == (4, 17):
                text = clean_text(rec['text'])
                if not text:
                    raise ValueError('empty displayed choice')
                rows.append({'line': len(rows)+1, 'source': filename, 'offset': rec['offset'],
                             'kind': 'choice', 'target': rec['target'], 'text': text})
                counts['choices'] += 1
                file_counts['choices'] += 1
            elif op == (4, 16):
                # playSnr 0x182B5C discards getText(false); no visible question banner.
                counts['undisplayed_selection_prompts'] += 1
            elif op == (4, 18):
                counts['choice_groups'] += 1
        counts['labels'] += len(labels)
        files[filename] = {'bytes': len(raw), 'sha256': digest, 'commands': len(records),
                           'labels': len(labels), 'flow': flow, **file_counts}
    expected_counts = (46552, 15357, 1530, 150, 75, 316)
    actual = tuple(counts[k] for k in ('commands','body','thought','choices','choice_groups','labels'))
    if actual != expected_counts:
        raise ValueError(f'unexpected parsed counts: {actual}')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(''.join(r['text']+'\n' for r in rows), encoding='utf-8-sig', newline='\n')
    summary = {'counts': dict(counts), 'files': files, 'segment_rows': len(rows),
               'multi_segment_pages': 0, 'rows': len(rows), 'bytes': out.stat().st_size,
               'sha256': hashlib.sha256(out.read_bytes()).hexdigest(),
               'characters': sum(len(r['text']) for r in rows),
               'unresolved': 0, 'unknown_commands': 0, 'unconsumed_bytes': 0,
               'layout': 'single: new buffer per message; layout line breaks joined'}
    if audit:
        audit.mkdir(parents=True, exist_ok=True)
        (audit/'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')
        (audit/'rows.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False)+'\n' for r in rows), encoding='utf-8', newline='\n')
    print(json.dumps({k:v for k,v in summary.items() if k!='files'}, ensure_ascii=False, indent=2))
    return summary


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--resources', required=True, type=Path)
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--audit', type=Path)
    args = ap.parse_args()
    extract(args.resources, args.out, args.audit)
