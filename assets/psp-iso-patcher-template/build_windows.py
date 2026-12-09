"""Build a new Windows EXE with this project's exact config and payload."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="PSP_简体中文补丁")
    args = parser.parse_args()
    if not args.name.strip() or any(c in args.name for c in '\\/:*?"<>|\r\n\0'):
        raise ValueError("EXE name must be a plain filename stem")
    root = Path(__file__).resolve().parent
    output = root / "dist" / (args.name + ".exe")
    if output.exists():
        raise FileExistsError("Keep existing candidates; create a fresh versioned project")
    import tkinter
    import tkinter.ttk
    import PyInstaller
    tkinter.Tcl()
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed",
                    "--name", args.name, "--distpath", str(root / "dist"), "--workpath", str(root / "build"),
                    "--specpath", str(root / "build"), "--add-data", str(root / "payload.zip") + ";.",
                    "--add-data", str(root / "patcher_config.json") + ";.", str(root / "patcher.py")], check=True, cwd=root)
    config = json.loads((root / "patcher_config.json").read_text("utf-8"))
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    check = {"app_entry": "patcher", "required_members": ["_tkinter.pyd", "tcl86t.dll", "tk86t.dll"],
             "embedded_payloads": {name: {"size": (root / name).stat().st_size, "sha256": sha(root / name)}
                                   for name in ("payload.zip", "patcher_config.json")},
             "required_strings": ["PSP_ISO_FILE_XOR_ZLIB_V1", "生成汉化 ISO", "_简体中文.iso"],
             "forbidden_strings": ["内部文件校验版", "兼容不同镜像布局"]}
    (root / "pyinstaller_check_manifest.json").write_text(json.dumps(check, ensure_ascii=False, indent=2), "utf-8")
    print(json.dumps({"exe": str(output), "size": output.stat().st_size, "sha256": sha(output),
                      "title": config["title"], "python": sys.version, "pyinstaller": PyInstaller.__version__}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
