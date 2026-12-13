"""批量提取：成品文件名 = 游戏资源文件名（zip 去扩展名）。

_src_batch/<去掉 [标签] 的资源名>/  →  提取结果/<资源名>.txt
"""
import _ptp_source_config_e4007157ff as _ptp_config
import os, re, sys, json, subprocess
SRC = _ptp_config.value('input_2da264b9b6')
OUT = _ptp_config.value('input_22c07349c2')
RES = _ptp_config.value('input_0219691e69')
PY = sys.executable

def res_names():
    m = {}
    for z in sorted(os.listdir(RES)):
        if not z.lower().endswith('.zip'):
            continue
        base = z[:-4]
        key = re.sub('^\\[[^\\]]+\\]', '', base).strip()
        m[key] = base
    return m

def main():
    rn = res_names()
    rows = []
    for d in sorted(os.listdir(SRC)):
        p = os.path.join(SRC, d)
        if not os.path.isdir(p) or d.startswith('_'):
            continue
        out_name = rn.get(d, d)
        cmd = [PY, _ptp_config.value('input_c26d32a39f'), p, '--out-dir', OUT, '--out-name', out_name]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
        lines = r.stdout.strip().splitlines()
        if not lines:
            print('FAIL', d, r.stderr[:300])
            continue
        try:
            info = json.loads(lines[-1])
        except Exception:
            print('BAD', d, lines[-1][:200])
            continue
        info['res'] = out_name
        rows.append(info)
        print(f"{out_name} | lines={info.get('lines')} boxes={info.get('boxes')} multi={info.get('multi_boxes')} opts={info.get('opts')}")
    with open(os.path.join(SRC, '_batch_stats.json'), 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    print('TOTAL', len(rows))
if __name__ == '__main__':
    main()
