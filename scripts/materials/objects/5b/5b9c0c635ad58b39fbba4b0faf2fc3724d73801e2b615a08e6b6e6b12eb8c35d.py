from pathlib import Path
import json, struct, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]
from book_contract import Reader

def parse(raw):
    r = Reader(raw)
    header = [r.u32() for _ in range(7)]
    name = r.string()
    chapter_name = r.string()
    n = r.u32()
    refs = []
    for i in range(n):
        file_id = r.u32()
        pid = r.u32() | r.u32() << 32
        refs.append((file_id, pid))
    grids = []
    ngrids = r.u32()
    for i in range(ngrids):
        nrows = r.u32()
        assert nrows < 100000
        rows = []
        for j in range(nrows):
            index = r.u32()
            cells = r.cells()
            empty = r.u32()
            comment = r.u32()
            rows.append(dict(index=index, cells=cells, empty=empty, comment=comment))
        gridname = r.string()
        gtype = r.u32()
        tlen = r.u32()
        hrow = r.u32()
        grids.append(dict(name=gridname, type=gtype, text_length=tlen, header_row=hrow, rows=rows))
    return dict(name=name, chapter_name=chapter_name, refs=refs, grids=grids, end=r.pos, length=len(raw), strings=r.strings)
if __name__ == '__main__':
    raw = (ROOT / 'native_ui/AdvChapterData.raw').read_bytes()
    c = parse(raw)
    (ROOT / 'native_ui/chapter_parsed.json').write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding='utf8')
    print(c['name'], len(c['refs']), c['end'], len(raw), 'rest', raw[c['end']:c['end'] + 200].hex())
    print('grids', [(g['name'], len(g['rows']), g['rows'][0]['cells']) for g in c['grids']])
