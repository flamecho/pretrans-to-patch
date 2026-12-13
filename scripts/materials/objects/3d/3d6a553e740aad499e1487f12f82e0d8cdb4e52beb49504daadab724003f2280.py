"""Verify the repaired full-screen fields, every rendered face and Eden IPS name."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import verify_shini_repair as verifier
from shini_dictionary import BUILD_ID
if __name__ == '__main__':
    verifier.VERSION = '0.3.0'
    verifier.OUT = Path(__file__).resolve().parents[1] / _ptp_config.value('input_23f7289b59')
    verifier.IPS_NAME = f'atmosphere/exefs_patches/Shini_zh_102/{BUILD_ID.upper()}.ips'
    verifier.verify()
