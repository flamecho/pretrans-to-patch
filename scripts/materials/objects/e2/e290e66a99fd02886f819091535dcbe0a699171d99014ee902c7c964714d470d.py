raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import UnityPy
p = _ptp_config.value('input_a09140ec1d')
e = UnityPy.load(p)
for o in e.objects:
    if o.type.name == 'Texture2D':
        n = o.peek_name() or ''
        if 'Atlas' in n:
            x = o.read()
            print(n, 'path', o.path_id, 'type', type(x).__name__)
            for k in ('m_Width', 'm_Height', 'm_TextureFormat', 'm_MipCount', 'm_IsReadable', 'm_IsPreProcessed', 'm_PlatformBlob', 'image', 'image_data', 'm_ImageData'):
                try:
                    v = getattr(x, k)
                    if isinstance(v, (bytes, bytearray)):
                        s = f'bytes {len(v)} {v[:16].hex()}'
                    else:
                        s = repr(v)[:300]
                    print(k, s)
                except Exception as ex:
                    print(k, 'NA', type(ex).__name__)
            try:
                im = x.image
                print('image mode size', im.mode, im.size)
                im.save(_ptp_config.value('input_51b7287da9'))
            except Exception as ex:
                print('imageERR', type(ex).__name__, repr(str(ex)))
