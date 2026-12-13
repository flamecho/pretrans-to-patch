"""Independent native reads for the remaining serialized English strings."""
from pathlib import Path
import json, sys
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT), str(ROOT / 'native_ui'), str(ROOT / 'native_ui/vendor')]
from trace_literals import disassemble

def main():
    selected = {'UguiListViewWithPool', 'FontFallbackSettingsRuntime', 'FontFallbackSettingsInEditor', 'FontSettings', 'MyUguiSaveLoadCarousel', 'UguiIndexTextTMP', 'SystemUiDialog2Button', 'SystemUiDebugMenu', 'SystemUiDialog1Button', 'DebugPrint', 'SystemUi', 'MyDialog', 'MyUguiSoundRoomItem', 'MyUguiMovieGalleryItem', 'MyUguiFlowerGalleryItem', 'MyBacklogItem'}
    rows = disassemble(selected)
    (HERE / 'selected_consumers.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    for row in rows:
        print(row['method']['type'] + '.' + row['method']['name'], 'LITERALS', row['literals'])
        print('\n'.join((l for l in row['disassembly'] if ';' in l or ('#0x' in l and ('ldr' in l or 'str' in l)))))
if __name__ == '__main__':
    main()
