"""Create a new title-specific project from proven same-length replacements."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
import zlib

from iso_files import ISOImage, canonical

FORMAT = "PSP_ISO_FILE_XOR_ZLIB_V1"
CHUNK = 1 << 20


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build(source, replacements, project, title, disc_id, version):
    source, replacements, project = Path(source).resolve(), Path(replacements).resolve(), Path(project).resolve()
    if project.exists():
        raise FileExistsError("Project output already exists; choose a new directory")
    if not replacements.is_dir() or not title.strip() or not disc_id.strip() or any(c in title + disc_id for c in "\r\n\0"):
        raise ValueError("Provide an existing replacement tree, a title and a proven disc ID")
    selected = {}
    for path in replacements.rglob("*"):
        if path.is_symlink() or path.is_junction():
            raise ValueError("Replacement links are not supported")
        if path.is_file():
            key = canonical(path.relative_to(replacements).as_posix())
            if key in selected:
                raise ValueError("Ambiguous replacement path: " + key)
            selected[key] = path
    if not selected:
        raise ValueError("No replacements supplied")
    manifest = {"format": FORMAT, "version": version, "disc_id": disc_id,
                "game": title, "runtime_tested": False,
                "identity_rule": "All normalized internal paths, lengths and SHA256; whole-ISO size/hash/LBA are informational only",
                "files": [], "segments": []}
    project.mkdir(parents=True)
    try:
        with ISOImage(source) as original, zipfile.ZipFile(project / "payload.zip", "x", compression=zipfile.ZIP_STORED) as payload:
            if set(selected) - set(original.files):
                raise ValueError("Replacement path not found in source ISO")
            for key, info in sorted(original.files.items()):
                if key in selected and selected[key].stat().st_size != info["size"]:
                    raise ValueError("Replacement length differs; prove a growth/rebuild strategy before extending the template: " + key)
                before, after = hashlib.sha256(), hashlib.sha256()
                replacement = selected[key].open("rb") if key in selected else None
                try:
                    for offset in range(0, info["size"], CHUNK):
                        size = min(CHUNK, info["size"] - offset)
                        a = original.read(key, offset, size)
                        b = replacement.read(size) if replacement else a
                        if len(b) != size:
                            raise ValueError("Replacement changed or was truncated: " + key)
                        before.update(a)
                        after.update(b)
                        if a == b:
                            continue
                        delta = bytes(x ^ y for x, y in zip(a, b))
                        left = len(delta) - len(delta.lstrip(b"\0"))
                        right = len(delta.rstrip(b"\0"))
                        delta = delta[left:right]
                        compressed = zlib.compress(delta, 9)
                        name = f"segments/{len(manifest['segments']):06d}.xor.zlib"
                        payload.writestr(name, compressed)
                        manifest["segments"].append({"file": key, "relative_offset": offset + left,
                            "size": len(delta), "source_sha256": sha(a[left:right]), "target_sha256": sha(b[left:right]),
                            "payload": name, "xor_sha256": sha(delta), "compressed_sha256": sha(compressed),
                            "compressed_size": len(compressed)})
                finally:
                    if replacement:
                        replacement.close()
                manifest["files"].append({"path": key, "size": info["size"],
                                          "source_sha256": before.hexdigest(), "target_sha256": after.hexdigest()})
            if not manifest["segments"]:
                raise ValueError("No differences found; no patch is needed")
            payload.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))
        config = {"title": title, "disc_id": disc_id, "tool_version": version,
                  "payload_sha256": sha((project / "payload.zip").read_bytes())}
        (project / "patcher_config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), "utf-8")
        (project / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), "utf-8")
        for name in ("patcher.py", "iso_files.py", "build_windows.py"):
            shutil.copyfile(Path(__file__).resolve().parent / name, project / name)
        provenance = {"template": "pretrans-to-patch/assets/psp-iso-patcher-template", "source_iso": str(source),
                      "source_iso_size_informational_only": source.stat().st_size,
                      "files": len(manifest["files"]), "segments": len(manifest["segments"]), "runtime_tested": False}
        (project / "build_provenance.json").write_text(json.dumps(provenance, ensure_ascii=False, indent=2), "utf-8")
        return provenance
    except Exception:
        # Retain partial work for diagnosis; never remove an uncertain output.
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-iso", type=Path, required=True)
    parser.add_argument("--replacements", type=Path, required=True)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--disc-id", required=True)
    parser.add_argument("--version", default="1.0.0")
    args = parser.parse_args()
    print(json.dumps(build(args.source_iso, args.replacements, args.project, args.title, args.disc_id, args.version), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
