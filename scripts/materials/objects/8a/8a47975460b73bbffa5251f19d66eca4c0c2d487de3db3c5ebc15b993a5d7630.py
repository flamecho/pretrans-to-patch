"""Bind the text audit to Water's independently traced native scalar."""
import _ptp_source_config_b76081052e as _ptp_config
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import sys
WORK = Path(_ptp_config.value('input_bf115a7823'))
REPORT = Path(_ptp_config.value('input_8d72e59e65'))
sys.path.insert(0, str(WORK / 'agent_native'))
from native_scalar_water import NativeScalar

class WaterScalar(NativeScalar):

    def __init__(self, glyph_map=None):
        super().__init__(mapping=glyph_map)
        self.mapping = glyph_map
        config_path = REPORT / 'agent_native/native-config.json'
        assert hashlib.sha256(self.elf).hexdigest() == self.config['original_elf_sha256']
        self.contract = {'width_px': 392, 'columns': 28, 'font_size': 14, 'line_spacing': 4, 'max_rows': 3, 'height_px': 50, 'native_metrics': hex(self.config['native_metrics']), 'native_display_origin': [38, 207], 'native_frame_evidence': 'Water body setup 0x123e4/0x123f4 adds 38,39; 0x123fc..0x12410 size14/columns28/gap4. Settled frame 0x5c30..0x5c50:0,168. PSP screen272; fourth row lower ink exceeds screen.', 'native_config_sha256': hashlib.sha256(config_path.read_bytes()).hexdigest(), 'original_elf_sha256': self.config['original_elf_sha256']}

    @lru_cache(maxsize=None)
    def measure(self, text, columns=255, font_size=14, line_spacing=4):
        return super().measure(text, columns, font_size, line_spacing)

    @lru_cache(maxsize=None)
    def advance(self, char):
        return super().advance(char)
