pass
from pathlib import Path
import argparse, collections, hashlib, json, re, struct
from director_support import ROOT, chunks, cjson, jp, member_metadata
STEMS = ('prologue', 'main', 'mEvent', 'sisatu', 'deto', 'ending', 'kyotu')
TITLE = '[PC-JP]王宮夜想曲'
WORK = ROOT
W = re.compile('[^ \\t\\r\\n]+')
COMMANDS = {'0', 'end', 'bunki', 'goto', 'senLP', 'rnd', 'henLP', 'henCP', 'zenCP', 'henStress', 'oto'}
GIFT_OPTIONS = {'ev234sen1', 'ev238sen2', 'ev242sen2', 'ev246sen2', 'ev250sen2', 'ev254sen2', 'ev258sen2'}

def words(s):
    return W.findall(s)

def load_members():
    output = {}
    for stem in STEMS:
        p = next((p for p in (ROOT / 'input').iterdir() if p.stem == stem))
        b = p.read_bytes()
        cm = chunks(b)
        folder = ROOT / 'decompiled' / stem / 'chunks'
        keys = cjson(next(folder.glob('KEY_*')))['entries']
        meta = member_metadata(stem)
        members = []
        for k in keys:
            if k['fourCC'] != 'STXT':
                continue
            parent = k['castID']
            child = k['sectionID']
            m = meta[parent]
            assert m['type'] == 3, (stem, parent, m['type'])
            tag, off, size = cm[child]
            assert tag == 'STXT'
            head, n, attrs = struct.unpack_from('>III', b, off + 8)
            assert head == 12 and n <= size - 12
            text = b[off + 20:off + 20 + n].decode('cp932', 'strict')
            members.append({'name': m['name'], 'text': text, 'cast': parent, 'chunk': child, 'offset': off})
        output[stem] = members
    return output

class Extractor:

    def __init__(self, name):
        self.name = name
        self.members = load_members()
        self.idx = {k: {m['name'].lower(): m for m in v} for k, v in self.members.items()}
        self.names = {}
        self.codes = []
        for line in self.get('kyotu', 'yobinaData')['text'].split('\r'):
            w = words(line)
            self.names[w[2]] = w[0]
            self.codes.append(w[2])
        self.places = {int(w[0]): w[1] for line in self.get('kyotu', 'basyoData')['text'].split('\r') if (w := words(line))}
        self.adana = {int(e): i + 1 for i, line in enumerate(self.get('kyotu', 'adanaEventData')['text'].split('\r')) for e in words(line)}
        self.routes = collections.defaultdict(set)
        for stem, ms in self.members.items():
            for m in ms:
                if not m['name'].startswith('dEv') or m['name'].endswith('Mkr'):
                    continue
                marker = self.idx[stem].get((m['name'] + 'Mkr').lower())
                if not marker:
                    continue
                for cond, ev in zip(m['text'].split('\r'), marker['text'].split('\r')):
                    evw = words(ev)
                    if evw:
                        for n in re.findall('gkyaraNum=(\\d+)', cond, re.I):
                            self.routes[int(evw[0])].add(int(n))
        self.rows = []
        self.map = []
        self.audit = []
        self.used = set()
        self.options = set()
        self.stats = collections.Counter()

    def get(self, stem, name):
        return self.idx[stem][name.lower()]

    def add(self, text, kind, stem, member, row, **extra):
        assert text and (not any((c in text for c in '\r\n\x00�'))), (stem, member, row, text)
        self.rows.append(text)
        self.map.append({'line': len(self.rows), 'kind': kind, 'file': stem, 'member': member, 'record': row, **extra})
        self.stats[kind] += 1

    def context(self, stem, member):
        ev = re.fullmatch('serihu_ev(\\d+)', member, re.I)
        if ev:
            num = int(ev[1])
            if num in self.adana:
                return [self.codes[self.adana[num] - 1]]
            if self.routes[num]:
                return [self.codes[n - 1] for n in sorted(self.routes[num])]
            data = self.get(stem, 'data_ev' + ev[1])['text']
            actors = set((words(x)[0] for x in data.split('\r') if words(x))) & set(self.codes[:6])
            if len(actors) == 1:
                return list(actors)
            raise ValueError(('Event route needs evidence', stem, member, self.routes[num], actors))
        m = re.match('serihu_(?:hou|deto|dousiyou|syou|sekyo|kyou)(?:kan|wm|end)?([1-6])', member, re.I)
        if m:
            return [self.codes[int(m[1]) - 1]]
        return self.codes[:6]

    def render(self, raw, stem, member, row, speaker, **extra):
        w = words(raw)
        if len(w) < 3 or w[2] == '0':
            return
        assert w[0] in ('0', '1', '2'), (stem, member, row, raw)
        text = w[2]
        if len(w) > 3:
            self.audit.append({'type': 'word3_truncation', 'file': stem, 'member': member, 'record': row, 'raw': raw, 'display': text})
        wrap = int(w[0])
        if wrap == 1:
            text = '（' + text + '）'
        elif wrap == 2:
            text = '「' + text + '」'
        contexts = self.context(stem, member) if '#' in text or speaker == 'Who' else [None]
        if "'" in text:
            if member.lower() in ('serihu_sisatu1', 'serihu_cahou5'):
                places = range(14, 21)
            elif member.lower() == 'serihu_sisatu2':
                places = (16, 17, 18, 19)
            else:
                places = range(11, 21)
        else:
            places = [None]
        for context in contexts:
            for place in places:
                out = text.replace('^', self.name)
                if context:
                    out = out.replace('#', self.names[context])
                if place:
                    out = out.replace("'", self.places[place])
                out = out.replace('$', '')
                assert not any((c in out for c in ('#', '^', "'", '$'))), (stem, member, row, out)
                if out[-1] not in '！？）。」':
                    out += '。'
                    self.stats['engine_period'] += 1
                if speaker == 'Togaki':
                    label = ''
                    kind = 'narration'
                elif speaker == 'Me':
                    label = self.name
                    kind = 'thought' if wrap == 1 else 'dialogue'
                elif speaker == 'Who':
                    label = self.names[context]
                    kind = 'dialogue'
                else:
                    label = self.names[speaker]
                    kind = 'thought' if wrap == 1 else 'dialogue'
                if label and wrap == 0:
                    out = '「' + out + '」'
                self.add(label + out, kind, stem, member, row, speaker=speaker, context=context, place=place, **extra)
        self.used.add((stem, member, row))
        self.stats['source_records'] += 1
        self.stats['soft_returns'] += text.count('$')
        self.stats['heroine_macros'] += text.count('^')
        self.stats['nickname_macros'] += text.count('#')
        self.stats['location_macros'] += text.count("'")

    def option(self, stem, name, rows=None):
        rec = self.get(stem, name)
        for n, line in enumerate(rec['text'].split('\r'), 1):
            if rows is not None and n not in rows:
                continue
            key = (stem, rec['name'], n)
            if key in self.options:
                continue
            w = words(line)
            if len(w) < 2 or w[1] == '0':
                continue
            columns = range(1, len(w)) if stem == 'main' and name.lower() in GIFT_OPTIONS else [1]
            if len(w) > 2 and columns == [1]:
                self.audit.append({'type': 'option_word2_truncation', 'file': stem, 'member': rec['name'], 'record': n, 'raw': line, 'display': w[1]})
            for col in columns:
                self.add(w[col], 'choice', stem, rec['name'], n, target=w[0], column=col + 1, offset=rec['offset'])
            self.options.add(key)

    def inspection_random(self):
        selectors = ('ngHyoujou1Data', 'ngHyoujou2Data', 'ngHyoujou3Data', 'sisatuKaerouOkData', 'sisatuKaerouNgData', 'sisatuUkeOkData', 'sisatuUkeNgData')
        refs = collections.defaultdict(list)
        for name in selectors:
            for n, line in enumerate(self.get('sisatu', name)['text'].split('\r'), 1):
                w = words(line)
                assert len(w) % 2 == 0, (name, n, line)
                for code in w[::2]:
                    refs[code].append({'member': name, 'record': n})
        rec = self.get('sisatu', 'sisatuSerihuData')
        seen = set()
        for n, line in enumerate(rec['text'].split('\r'), 1):
            w = words(line)
            if len(w) < 2 or w[0] not in refs or w[0] in seen:
                continue
            assert len(w) == 2, (n, line)
            self.render('0 ' + w[0] + ' ' + w[1], 'sisatu', rec['name'], n, 'Ca', offset=rec['offset'], random_selectors=refs[w[0]])
            seen.add(w[0])
            self.stats['inspection_random'] += 1
        assert seen == set(refs), (seen, set(refs))

    def paired(self, stem, rec):
        name = rec['name']
        data = self.get(stem, name.replace('serihu_', 'data_', 1))
        dl = data['text'].split('\r')
        sl = rec['text'].split('\r')
        for n, line in enumerate(dl, 1):
            dw = words(line)
            if not dw:
                continue
            code = dw[0]
            if code.startswith('sentaku'):
                if stem == 'deto' and re.fullmatch('data_(syou|sekyo)[1-6]', data['name'], re.I):
                    group = (n - 1) // 20
                    self.option(stem, dw[1], set(range(group * 3 + 1, group * 3 + 4)))
                else:
                    self.option(stem, dw[1])
                continue
            if code in COMMANDS:
                if n <= len(sl) and len(words(sl[n - 1])) >= 3 and (words(sl[n - 1])[2] != '0'):
                    self.audit.append({'type': 'non_display_text', 'file': stem, 'member': name, 'record': n, 'command': code, 'raw': sl[n - 1]})
                continue
            assert code in self.names or code in ('Me', 'Who', 'Togaki'), (stem, name, n, dw)
            assert n <= len(sl), (stem, name, n, len(sl))
            self.render(sl[n - 1], stem, name, n, code, offset=rec['offset'], data_member=data['name'], data_record=n)

    def common(self):
        for rec in self.members['kyotu']:
            if not rec['name'].startswith('serihu_'):
                continue
            for n, line in enumerate(rec['text'].split('\r'), 1):
                w = words(line)
                if len(w) < 3 or w[2] in ('0', 'CA'):
                    continue
                code = 'Ca' if rec['name'].lower().endswith('ca') else self.codes[n - 1]
                self.render(line, 'kyotu', rec['name'], n, code, offset=rec['offset'])

    def literal_scripts(self):
        scripts = ['main/BehaviorScript_261.ls', 'main/BehaviorScript_262.ls', 'main/BehaviorScript_263.ls', 'main/BehaviorScript_264.ls', 'main/BehaviorScript_361.ls', 'main/BehaviorScript_362.ls', 'mEvent/BehaviorScript_341.ls', 'mEvent/BehaviorScript_342.ls']
        for name in scripts:
            src = (ROOT / 'lingo' / name).read_text(encoding='utf-8')
            for i, line in enumerate(src.splitlines(), 1):
                m = re.search('(?:moji|serihu) = "([^"]*)"|sprite\\(22\\)\\.hukimojion\\("([^"]*)"\\)', line)
                if m:
                    self.add(self.name + (m[1] if m[1] is not None else m[2]), 'thought', name.split('/')[0], name, i, direct=True)

    def run(self):
        self.common()
        for stem in STEMS:
            if stem == 'kyotu':
                continue
            records = sorted((m for m in self.members[stem] if m['name'].startswith('serihu_')), key=lambda m: [1, int(m['name'][9:])] if re.fullmatch('serihu_ev\\d+', m['name']) else [0, m['name']])
            for rec in records:
                if rec['name'] == 'serihu_dance':
                    for n, line in enumerate(rec['text'].split('\r'), 1):
                        before = len(self.rows)
                        self.names['UnknownDance'] = '？？？'
                        self.render(line, stem, rec['name'], n, 'UnknownDance', offset=rec['offset'])
                    continue
                self.paired(stem, rec)
            if stem == 'sisatu':
                self.inspection_random()
        rec = self.get('main', 'houKaiwaSentakusiDB')
        for n, line in enumerate(rec['text'].split('\r'), 1):
            for col, text in enumerate(words(line), 1):
                self.add(text, 'choice', 'main', rec['name'], n, column=col, offset=rec['offset'])
        self.literal_scripts()
        return self

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--name', required=True)
    p.add_argument('--out', default=str(WORK.parent / '提取结果' / f'{TITLE}.txt'))
    args = p.parse_args()
    ex = Extractor(args.name).run()
    output = Path(args.out)
    output.parent.mkdir(exist_ok=True)
    output.write_text('\n'.join(ex.rows) + '\n', encoding='utf-8-sig', newline='\n')
    for name, value in [('source_map.json', ex.map), ('source_audit.json', ex.audit), ('statistics.json', dict(ex.stats))]:
        (WORK / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    print('ROWS', len(ex.rows), 'BY TYPE', dict(ex.stats))
    print('SHA256', hashlib.sha256(output.read_bytes()).hexdigest())
if __name__ == '__main__':
    main()
