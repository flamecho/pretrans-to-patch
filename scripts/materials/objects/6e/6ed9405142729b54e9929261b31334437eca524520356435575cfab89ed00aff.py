"""Project bindings for retained generic independent ISO fixture helpers."""
from pathlib import Path
import json
import subprocess
import sys
WORK = Path(__file__).resolve().parent
REPORT = WORK / 'text_audit'

def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def stage(message):
    print(message, flush=True)
    subprocess.run([sys.executable, '-B', '-X', 'utf8', str(WORK / 'record_progress.py'), message], check=True)
