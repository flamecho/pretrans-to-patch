"""Build the PSP template COPY/ZLIB extension from proven native replacements.

Select this extension only after establishing the title's native relocation
contract. The mandatory base template and its equal-length guard stay intact.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
import zlib

from iso_files import ISOImage, canonical, BLOCK

FORMAT = "PSP_ISO_FILE_COPY_ZLIB_V2"
CHUNK = 65536


def file_sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build(source, replacements, project, title, disc_id, version, allow_growth=False):
    source, replacements, project = Path(source).resolve(), Path(replacements).resolve(), Path(project).resolve()
    if project.exists():
        raise FileExistsError("Project exists; retain prior work and use a new directory")
    if not replacements.is_dir() or not title.strip() or not disc_id.strip() or any(c in title + disc_id for c in "\r\n\0"):
        raise ValueError("Supply a replacement tree, title and proven disc identity")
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
    manifest = {"format": FORMAT, "version": version, "disc_id": disc_id, "game": title, "runtime_tested": False,
                "identity_rule": "All normalized internal paths, lengths and full SHA256; resolve the current ISO's extents for each run",
                "files": [], "segments": []}
    literal_bytes, target_bytes, changed = 0, 0, 0
    initial = source.stat()
    with ISOImage(source) as original:
        if set(selected) - set(original.files):
            raise ValueError("Replacement path not present in source ISO")
        for key, replacement in selected.items():
            old_size, new_size = original.files[key]["size"], replacement.stat().st_size
            if new_size < old_size:
                raise ValueError("Shrinking members needs separate validation; retain the original tail or adapt deliberately: " + key)
            if new_size != old_size and not allow_growth:
                raise ValueError("Member grows; establish native relocation evidence, then explicitly select --allow-growth: " + key)
            if new_size > 0xffffffff:
                raise ValueError("Member exceeds the supported directory length")
        project.mkdir(parents=True)
        with zipfile.ZipFile(project / "payload.zip", "x", compression=zipfile.ZIP_STORED) as archive:
            for key, info in sorted(original.files.items()):
                source_hash = original.digest(key)
                seen = set()
                for alias in original.aliases[key]:
                    identity = tuple((s["physical"], s["size"]) for s in alias["spans"])
                    if identity not in seen:
                        seen.add(identity)
                        if alias["size"] != info["size"] or original.digest_entry(alias) != source_hash:
                            raise ValueError("Source namespace copies do not match: " + key)
                replacement = selected.get(key)
                size = replacement.stat().st_size if replacement else info["size"]
                target_hash = file_sha(replacement) if replacement else source_hash
                row = {"path": key, "source_size": info["size"], "target_size": size,
                       "source_sha256": source_hash, "target_sha256": target_hash}
                target_bytes += size
                if size != info["size"] or target_hash != source_hash:
                    changed += 1
                    index = {}
                    for offset in range(0, info["size"], CHUNK):
                        value = original.read(key, offset, min(CHUNK, info["size"] - offset))
                        index.setdefault((len(value), hashlib.blake2s(value, digest_size=16).digest()), offset)
                    operations, literals, pending = [], bytearray(), None

                    def flush_copy():
                        nonlocal pending
                        if pending is not None:
                            operations.append({"kind": "copy", "offset": pending[0], "size": pending[1]})
                            pending = None

                    def flush_data():
                        nonlocal literal_bytes
                        if literals:
                            value = bytes(literals)
                            compressed = zlib.compress(value, 9)
                            name = f"data/{len(manifest['segments']):06d}.zlib"
                            archive.writestr(name, compressed)
                            entry = {"kind": "data", "size": len(value), "payload": name,
                                     "sha256": hashlib.sha256(value).hexdigest(), "compressed_sha256": hashlib.sha256(compressed).hexdigest()}
                            operations.append(entry)
                            manifest["segments"].append({"file": key, **entry})
                            literal_bytes += len(value)
                            literals.clear()

                    digest, logical = hashlib.sha256(), 0
                    with replacement.open("rb") as target:
                        while value := target.read(CHUNK):
                            digest.update(value)
                            match = None
                            if logical + len(value) <= info["size"] and original.read(key, logical, len(value)) == value:
                                match = logical
                            else:
                                candidate = index.get((len(value), hashlib.blake2s(value, digest_size=16).digest()))
                                if candidate is not None and original.read(key, candidate, len(value)) == value:
                                    match = candidate
                            if match is None:
                                flush_copy()
                                if len(literals) + len(value) > BLOCK:
                                    flush_data()
                                literals.extend(value)
                            else:
                                flush_data()
                                if pending is not None and pending[0] + pending[1] == match:
                                    pending = (pending[0], pending[1] + len(value))
                                else:
                                    flush_copy()
                                    pending = (match, len(value))
                            logical += len(value)
                    flush_copy()
                    flush_data()
                    if logical != size or digest.hexdigest() != target_hash:
                        raise ValueError("Replacement changed during build: " + key)
                    row["operations"] = operations
                manifest["files"].append(row)
            if not changed:
                raise ValueError("No differences; a patch is unnecessary")
            if literal_bytes >= target_bytes * 0.35:
                raise ValueError("Too much literal game data; improve copy matching before distribution")
            archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))
        after = source.stat()
        if (initial.st_size, initial.st_mtime_ns, initial.st_ino) != (after.st_size, after.st_mtime_ns, after.st_ino):
            raise ValueError("Source changed during build")
    if (project / "payload.zip").stat().st_size >= 256 << 20:
        raise ValueError("Payload exceeds this builder's distribution guard")
    extension, template = Path(__file__).resolve().parent, Path(__file__).resolve().parents[2]
    config = {"title": title, "disc_id": disc_id, "tool_version": version, "payload_sha256": file_sha(project / "payload.zip")}
    for name, value in (("patcher_config.json", config), ("manifest.json", manifest)):
        (project / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", "utf-8")
    ui = (template / "patcher.py").read_text("utf-8-sig")
    tail = ui[ui.index("def main():"):]
    head = ('"""Accepted PSP template UI with the validated file-copy/growth extension."""\n'
            'from pathlib import Path\nimport argparse\nimport json\nimport queue\nimport sys\nimport threading\n'
            'from patch_engine import CONFIG, TITLE, DISC_ID, read_payload, inspect_source, transform\n'
            f'FORMAT = "{FORMAT}"\n\n')
    (project / "patcher.py").write_text(head + tail, "utf-8")
    for name in ("iso_files.py", "patch_engine.py"):
        shutil.copyfile(extension / name, project / name)
    builder = (template / "build_windows.py").read_text("utf-8-sig").replace("PSP_ISO_FILE_XOR_ZLIB_V1", FORMAT)
    (project / "build_windows.py").write_text(builder, "utf-8")
    provenance = {"template": "pretrans-to-patch/assets/psp-iso-patcher-template", "extension": "file-copy-growth",
                  "format": FORMAT, "source_iso_audit_path": str(source), "source_size_informational_only": initial.st_size,
                  "native_growth_evidence_must_be_retained_by_project": bool(allow_growth), "files": len(manifest["files"]),
                  "changed_files": changed, "literal_bytes": literal_bytes, "payload_bytes": (project / "payload.zip").stat().st_size,
                  "runtime_tested": False}
    (project / "build_provenance.json").write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", "utf-8")
    return provenance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-iso", type=Path, required=True)
    parser.add_argument("--replacements", type=Path, required=True)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--disc-id", required=True)
    parser.add_argument("--version", default="1.0.0")
    parser.add_argument("--allow-growth", action="store_true", help="Use only after proving this title's native relocation and dependency contract")
    args = parser.parse_args()
    print(json.dumps(build(args.source_iso, args.replacements, args.project, args.title, args.disc_id, args.version, args.allow_growth), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
