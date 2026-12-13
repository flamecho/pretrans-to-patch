"""Derive independent release checks, replacing obsolete sparse-fill assertions."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from context import *

def replace_once(text, before, after):
    assert text.count(before) == 1, before[:160]
    return text.replace(before, after)

def main():
    text = (FONT_WORK / 'verify_corrected_release.py').read_text('utf-8')
    text = text.replace("'shinobi_v112_zip_checks'", "'shinobi_v113_zip_checks'")
    text = replace_once(text, "def width(text, font, stress=False):\n    value = MACRO.sub('', expanded(text)).replace('\\t', '')", "def width(text, font, stress=False):\n    value = MACRO.sub('', expanded(text, stress)).replace('\\t', '')")
    text = text.replace("'sparse_font_preservation.json'", "'font_bake_manifest.json'")
    text = text.replace("'native_font_readback.json'", "'native_font_verification.json'")
    text = text.replace("manifest['version'] == '1.1.2'", "manifest['version'] == '1.1.3'")
    text = text.replace(_ptp_config.value('original_text_f7bd7d8fcd'), _ptp_config.value('replacement_text_14cba89cd0'))
    start = text.index("                    assert sha(font['raw']) == note['output_sha256']")
    end = text.index('                elif name in tables:', start)
    text = text[:start] + "                    assert sha(font['raw']) == note['output_sha256']\n                    assert note['source_outline_sha256'] == FONT_SHA == sha(FONT_PATH.read_bytes())\n                    assert font['prefix'] == original['prefix'] and font['footer'] == original['footer']\n                    assert font['raw'][:2] == original['raw'][:2]\n                    generated = {row['char']: row for row in note['source_records']}\n                    changed_indices = {font['mapping'][utf8key(char)] for char in generated}\n                    preserved = 0\n                    for key, index in original['mapping'].items():\n                        assert font['mapping'][key] == index\n                        if index not in changed_indices:\n                            assert fingerprint(original['glyphs'][index]) == fingerprint(font['glyphs'][index])\n                            preserved += 1\n                    assert all(utf8key(char) in font['mapping'] for char in required)\n                    for char, row in generated.items():\n                        bitmap, glyph = decode(font, char)\n                        assert fingerprint(glyph) == row['record_sha256']\n                        assert list(bitmap.getchannel('A').getbbox()) == row['ink_bounds']\n                        assert row['full_quantized_contour_inside_cell']\n                    native_note = next(row for row in native['fonts'] if row['file'] == name)\n                    assert native_note['sha256'] == sha(font['raw'])\n                    assert native_note['native_characters_checked'] == len(required)\n                    for char, digest in native_note['sample_records'].items():\n                        assert fingerprint(font['glyphs'][font['mapping'][utf8key(char)]]) == digest\n                    preview_note = next(row for row in manifest['font_preview_records'] if row['file'] == name)\n                    assert preview_note['sample_records'] == native_note['sample_records']\n                    assert preview_note['sha256'] == sha(font['raw'])\n                    font_proofs.append({'file': name, 'v1_0_0_sha256': sha(original['raw']),\n                                        'packaged_sha256': sha(font['raw']),\n                                        'uniform_source_raster_records_verified': len(generated),\n                                        'source_outline_sha256': FONT_SHA,\n                                        'native_lookup_and_final_preview_records_bound_to_package': True,\n                                        'original_unused_records_preserved': preserved,\n                                        'original_mapping_indices_palette_footer_preserved': True,\n                                        'required_characters': len(required),\n                                        'shared_baseline': note['settings']['baseline'],\n                                        'fit_exceptions': note['fit_exceptions']})\n" + text[end:]
    text = text.replace("summary['changed_variants'] == len(changes) == 2982", "summary['changed_variants'] == len(changes)")
    text = text.replace("'font_preservation': font_proofs", "'uniform_fonts': font_proofs")
    text = text.replace(_ptp_config.value('original_text_bd7991fb45'), _ptp_config.value('replacement_text_11637de800'))
    text = text.replace(_ptp_config.value('original_text_71df97ec54'), _ptp_config.value('replacement_text_a7c1136325'))
    path = TASK / 'verify_release.py'
    assert not path.exists()
    path.write_text(text, encoding='utf-8')
    compile(text, str(path), 'exec')
if __name__ == '__main__':
    main()
