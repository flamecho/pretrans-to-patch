raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image, ImageFont, ImageDraw
cells = np.load(_ptp_config.value('input_6d34ae907f'))
flat = cells.reshape(len(cells), -1)
fn = flat / (np.linalg.norm(flat, axis=1, keepdims=True) + 1e-06)
half = 'ｦｧｨｩｪｫｬｭｮｯｰｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜﾝﾞﾟ'
f = ImageFont.truetype(_ptp_config.value('input_ddfadcf83d'), 16)
vecs = []
for ch in half:
    img = Image.new('L', (16, 16), 0)
    ImageDraw.Draw(img).text((2, -2), ch, font=f, fill=255)
    a = np.asarray(img, dtype=np.float32)
    sq = a.reshape(16, 8, 2).mean(axis=2).reshape(-1)
    vecs.append(sq)
V = np.stack(vecs)
Vn = V / (np.linalg.norm(V, axis=1, keepdims=True) + 1e-06)
S = fn[:64] @ Vn.T
bi = S.argmax(axis=1)
bs = S.max(axis=1)
for i in range(64):
    print(f'cell {i:3d}: {half[bi[i]]} ({bs[i]:.2f})')
