raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
from continue_native_v011 import *
from pathlib import Path
from collections import Counter
from PIL import Image
p = Path(_ptp_config.value('input_7a8422785d'))
for n in ['0033_SH01_menu_option_on.png', '0038_dialog_btn_cancel_off.png', '0048_SH01_menu_newgame.png', '0059_SH02_name.png', '0157_SH06_txt_system_03.png', '0158_SH06_item_txt_status_on.png', '0302_SH09_name_aleksandr_0.png', '0332_SH12_plate_name_07_m.png', '0344_SH12_menu_btn_dictionary_on.png', '0477_sh11_name_4_2_on.png']:
    im = Image.open(p / n).convert('RGBA')
    a = im.getchannel('A')
    print(n, im.size, Counter(a.getdata()).most_common(8), a.getbbox())
