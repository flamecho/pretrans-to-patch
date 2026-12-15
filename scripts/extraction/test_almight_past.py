from almight_past import parse_script, simple_rebuild

sample = '//[c]\n*start\n[name text="甲"]「一[r]二」[m]三[l]四[c]\n[name text=""]五[c][c]'.encode()
rows, result = parse_script('sample', sample)
assert not result['issues'] and result['summary']['empty_click_count'] == 1
assert [row['text'] for row in rows] == ['甲「一二」', '三', '四', '五', '']
assert simple_rebuild('sample', sample) == [row['text'] for row in rows[:-1]]
for reader in (parse_script, simple_rebuild):
    try:
        reader('sample', b'[broken')
    except ValueError:
        continue
    raise AssertionError('unterminated tag accepted')
