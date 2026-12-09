"""Synthetic tests: no game, font, database or permanent fixture deletion."""
import argparse
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys

import pycdlib
from build_payload import build


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_iso(path, files, reverse=False):
    image = pycdlib.PyCdlib()
    image.new(interchange_level=4, vol_ident="TEMPLATE_TEST_ONLY")
    image.add_directory(iso_path="/PSP_GAME")
    handles = []
    for name in sorted(files, reverse=reverse):
        handle = io.BytesIO(files[name])
        handles.append(handle)
        image.add_fp(handle, len(files[name]), iso_path=name + ";1")
    image.write(str(path))
    image.close()


def relocate_second_extent(path):
    iso = pycdlib.PyCdlib()
    iso.open(str(path))
    entry = iso.get_record(iso_path="/PSP_GAME/DATA.BIN;1")
    original, parent = entry.extent_location() * 2048, entry.parent.extent_location() * 2048
    iso.close()
    with path.open("r+b") as stream:
        stream.seek(parent)
        directory = bytearray(stream.read(2048))
        position = 0
        while directory[position + 33:position + 33 + directory[position + 32]] != b"DATA.BIN;1":
            position += directory[position]
            assert position < 2048
        size = directory[position]
        first = bytearray(directory[position:position + size])
        second = bytearray(first)
        stream.seek(original + 4096)
        tail = stream.read(4096)
        stream.seek(0, 2)
        at = (stream.tell() + 2047) // 2048 * 2048
        stream.write(bytes(at - stream.tell()))
        stream.write(tail)
        first[25] |= 0x80
        first[10:18] = struct.pack("<I", 4096) + struct.pack(">I", 4096)
        second[2:10] = struct.pack("<I", at // 2048) + struct.pack(">I", at // 2048)
        second[10:18] = struct.pack("<I", 4096) + struct.pack(">I", 4096)
        directory = directory[:position] + first + second + directory[position + size:-size]
        stream.seek(parent)
        stream.write(directory)


def extracted(path):
    iso = pycdlib.PyCdlib()
    iso.open(str(path))
    result = {}
    try:
        for directory, _, names in iso.walk(iso_path="/"):
            for name in names:
                actual = directory.rstrip("/") + "/" + name
                value = io.BytesIO()
                iso.get_file_from_iso_fp(value, iso_path=actual)
                result[actual.rsplit(";", 1)[0]] = value.getvalue()
    finally:
        iso.close()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", type=Path, required=True)
    parser.add_argument("--build-exe", action="store_true")
    args = parser.parse_args()
    root = args.workdir.resolve()
    assert not root.exists(), "Retain prior tests; use a new directory"
    root.mkdir(parents=True)
    files = {"/PSP_GAME/DATA.BIN": bytes(range(256)) * 32, "/UMD_DATA.BIN": b"SYNTHETIC_ONLY_0001"}
    replacement = bytearray(files["/PSP_GAME/DATA.BIN"])
    replacement[3000:6200] = bytes([71]) * 3200
    expected = dict(files)
    expected["/PSP_GAME/DATA.BIN"] = bytes(replacement)
    source, alternate, multi = root / "source.iso", root / "reordered.iso", root / "multiextent.iso"
    make_iso(source, files)
    make_iso(alternate, files, True)
    with alternate.open("ab") as stream:
        stream.write(b"NON_GAME_PADDING" * 50)
    shutil.copyfile(alternate, multi)
    relocate_second_extent(multi)
    replacements = root / "replacements/PSP_GAME"
    replacements.mkdir(parents=True)
    (replacements / "DATA.BIN").write_bytes(replacement)
    project = root / "project"
    build(source, replacements.parent, project, "模板验证 简体中文补丁", "TEST-00001", "1.0.0-test")
    spec = importlib.util.spec_from_file_location("synthetic_patcher", project / "patcher.py")
    app = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(app)
    results = []
    for label, path in [("original", source), ("reordered_padding", alternate), ("multiextent_relocated", multi)]:
        assert extracted(path) == files
        before = sha(path)
        output = root / (label + "_patched.iso")
        result = app.transform(path, output)
        assert extracted(output) == expected and sha(path) == before
        a, b = path.read_bytes(), output.read_bytes()
        allowed = result["write_ranges"]
        for position, (left, right) in enumerate(zip(a, b)):
            if left != right:
                assert any(r["offset"] <= position < r["offset"] + r["size"] for r in allowed)
        if label == "multiextent_relocated":
            assert len(allowed) == 2
        results.append({"case": label, "write_ranges": len(allowed), "all_files_and_outside_bytes_verified": True})
    failures = []
    def reject(label, call):
        try:
            call()
        except (ValueError, FileExistsError) as exc:
            failures.append({"case": label, "error": str(exc)})
        else:
            raise AssertionError("Expected refusal: " + label)
    reject("same_path", lambda: app.transform(source, source))
    reject("existing_output", lambda: app.transform(source, root / "original_patched.iso"))
    corrupt = root / "changed_byte.iso"
    shutil.copyfile(source, corrupt)
    from iso_files import ISOImage
    with ISOImage(corrupt) as image:
        offset = next(image.slices("/UMD_DATA.BIN"))[0]
    with corrupt.open("r+b") as stream:
        stream.seek(offset)
        stream.write(b"X")
    reject("same_size_content_change", lambda: app.transform(corrupt, root / "refused.iso"))
    assert not (root / "refused.iso").exists()
    for label, data in [("missing", {"/UMD_DATA.BIN": files["/UMD_DATA.BIN"]}),
                        ("extra", dict(files, **{"/EXTRA.BIN": b"X"}))]:
        path = root / (label + ".iso")
        make_iso(path, data)
        reject(label, lambda path=path, label=label: app.transform(path, root / (label + "_refused.iso")))
    grow = root / "growth/PSP_GAME"
    grow.mkdir(parents=True)
    (grow / "DATA.BIN").write_bytes(bytes(replacement) + b"X")
    reject("replacement_growth", lambda: build(source, grow.parent, root / "growth_refused", "test", "TEST", "1"))
    frozen_payload = project / "payload.zip"
    saved_payload = frozen_payload.read_bytes()
    with frozen_payload.open("ab") as stream:
        stream.write(b"DRIFT")
    reject("payload_identity_drift", app.read_payload)
    frozen_payload.write_bytes(saved_payload)
    report = {"status": "PASS", "resource_free": True, "cases": results, "refusals": failures,
              "game_launched": False, "runtime_tested": False, "fixtures_retained_for_os_recycling": str(root)}
    if args.build_exe:
        subprocess.run([sys.executable, str(project / "build_windows.py"), "--name", "PSP_模板验证"], check=True)
        exe = project / "dist/PSP_模板验证.exe"
        subprocess.run([str(exe), "--self-check", "--result-json", str(root / "exe-self-check.json")], check=True, timeout=60)
        subprocess.run([str(exe), "--gui-self-test", str(root / "exe-gui.json")], check=True, timeout=60)
        gui = json.loads((root / "exe-gui.json").read_text("utf-8"))
        assert gui["mapped"] and gui["all_widgets_fit"] and gui["buttons"] == ["浏览…", "生成汉化 ISO"]
        output = root / "exe_multiextent_patched.iso"
        subprocess.run([str(exe), "--apply", str(multi), str(output), "--result-json", str(root / "exe-apply.json")], check=True, timeout=60)
        assert extracted(output) == expected
        report["windows_exe"] = {"size": exe.stat().st_size, "sha256": sha(exe), "actual_gui_and_multiextent_application_passed": True}
    (root / "template-test-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), "utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
