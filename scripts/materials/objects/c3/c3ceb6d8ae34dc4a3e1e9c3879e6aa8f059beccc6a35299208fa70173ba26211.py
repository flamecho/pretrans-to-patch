"""Patch reviewed soft breaks in the current CPK; retain font/image streams."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import struct
import subprocess

from hyakki_intake import WORK, REPORT, save_json, sha256, load_cpk, progress, read_akb
from hyakki_encoding import encode
from hyakki_native_cpu import NativeCPU
import hyakki_build_scripts as scripts
import hyakki_build_cpk as cpk_builder


ROOT = WORK / "build_v0_1_3"
SOURCE_CPK = WORK / "build_v0_1_2/replacements/PSP_GAME/USRDIR/DATA/DATA0.cpk"
TARGET_CPK = ROOT / "replacements/PSP_GAME/USRDIR/DATA/DATA0.cpk"


def load(path):
    return json.loads(Path(path).read_text("utf-8"))


def build_scripts():
    assert load(ROOT / "layout_proof_v0.1.3.json")["status"] == "PASS"
    helper = load_cpk()
    archive = helper.CPK(str(SOURCE_CPK))
    entries = {r["id"]: r for r in archive.entries}
    rows = [json.loads(s) for s in (ROOT / "translation_layout_v0.1.3.jsonl").read_text("utf-8").splitlines()]
    old_rows = [json.loads(s) for s in (REPORT / "translation_layout_working.jsonl").read_text("utf-8").splitlines()]
    changes = load(ROOT / "layout_changes_v0.1.3.json")
    changed_ids = sorted({r["member_id"] for r in changes})
    events = [json.loads(s) for s in (REPORT / "script_events.jsonl").read_text("utf-8").splitlines()]
    source_metas = {r["id"]: r for r in load(REPORT / "selected_members_by_id.json")}
    prior = {r["id"]: r for r in load(REPORT / "rebuilt_script_members_proof.json")["members"]}
    image = (ROOT / "translated_EBOOT.v0.1.3.elf").read_bytes()[192:]
    proofs = []
    for member in changed_ids:
        old_blob = archive.raw(entries[member])
        assert sha256(old_blob) == prior[member]["target_sha256"]
        old_order = [r for r in old_rows if r["member_id"] == member and r["kind"] == "message"]
        new_order = [r for r in rows if r["member_id"] == member and r["kind"] == "message"]
        edits = []
        cursor = 0
        for old, new in zip(old_order, new_order):
            assert old["identity"] == new["identity"]
            body = b"\t" + encode(old["wrapped"]).replace(b"\n", b"\r\r\n\t") + b"\r\r\n"
            at = old_blob.find(body, cursor)
            assert at >= cursor, (member, old["identity"])
            cursor = at + len(body)
            if new["wrapped"] != old["wrapped"]:
                replacement = b"\t" + encode(new["wrapped"]).replace(b"\n", b"\r\r\n\t") + b"\r\r\n"
                assert old["wrapped"].replace("\n", "") == new["wrapped"].replace("\n", "")
                edits.append((at, at + len(body), replacement, old["identity"]))
        result = bytearray()
        cursor = 0
        for start, end, replacement, identity in edits:
            assert start >= cursor
            result.extend(old_blob[cursor:start])
            result.extend(replacement)
            cursor = end
        result.extend(old_blob[cursor:])
        target = ROOT / "script_members" / f"{member:05d}" / entries[member]["name"]
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            assert target.read_bytes() == result
        else:
            target.write_bytes(result)
        tree_path = ROOT / "native_target_trees" / f"{member:05d}.json"
        if tree_path.exists():
            tree = load(tree_path)
            assert tree["parsed_sha256"] == sha256(result)
        else:
            tree = NativeCPU(image).parse(bytes(result))
            save_json(tree_path, tree)
        baseline = load(REPORT / "native_target_trees" / f"{member:05d}.json")
        assert tree["labels"] == baseline["labels"]
        assert tree["counters"][:4] == baseline["counters"][:4]
        assert tree["counters"][4] - baseline["counters"][4] == sum(
            n["wrapped"].count("\n") - o["wrapped"].count("\n") for o, n in zip(old_order, new_order))
        assert [scripts.canonical_control(c) for c in tree["commands"]] == [scripts.canonical_control(c) for c in baseline["commands"]]
        messages = [c for c in tree["commands"] if c["name"] == "MESSAGE"]
        assert len(messages) == len(new_order)
        for command, expected in zip(messages, new_order):
            assert scripts.message_text(command) == expected["wrapped"]
        proofs.append({"id": member, "name": entries[member]["name"], "path": str(target),
                       "source_sha256": sha256(old_blob), "target_sha256": sha256(result),
                       "changed_pages": len(edits), "counters": tree["counters"], "label_count": len(tree["labels"]),
                       "command_attribute_content_counts_preserved": True,
                       "all_non_display_controls_labels_and_flat_wording_preserved": True})
        save_json(ROOT / "rebuilt_scripts_v0.1.3.json", {"status": "IN_PROGRESS", "members": proofs})
        if len(proofs) % 15 == 0:
            progress(f"v0.1.3旁白软换行脚本{len(proofs)}/{len(changed_ids)}份原生解析回读通过，控制树/页数/索引计数保持。")
        print("PASS script", member, len(edits), flush=True)
    assert sum(r["changed_pages"] for r in proofs) == len(changes)
    akb_old = archive.raw(entries[4])
    assert sha256(akb_old) == prior[4]["target_sha256"]
    akb = read_akb(akb_old)
    out = bytearray(akb_old)
    new_proofs = {r["id"]: r for r in proofs}
    all_counts = []
    for row in load(REPORT / "native_source_all_scripts_proof.json")["members"]:
        actual = new_proofs.get(row["member_id"], prior[row["member_id"]])
        index = row["akb_record"]
        record = akb["records"][index]
        assert record["name"].lower() == actual["name"].lower()
        assert record["values"][4] == actual["label_count"]
        struct.pack_into("<5I", out, 44 + akb["header"][1] * 8 + index * 40 + 20, *actual["counters"])
        all_counts.append(actual["counters"])
    maxima = [max(r[i] for r in all_counts) for i in range(5)]
    struct.pack_into("<5I", out, 20, *maxima)
    assert read_akb(out)["header"][5:10] == maxima
    akb_path = ROOT / "script_members/00004/KSLIST.AKB"
    akb_path.parent.mkdir(exist_ok=True)
    if akb_path.exists():
        assert akb_path.read_bytes() == out
    else:
        akb_path.write_bytes(out)
    proofs.append({"id": 4, "name": "KSLIST.AKB", "path": str(akb_path),
                   "source_sha256": sha256(akb_old), "target_sha256": sha256(out),
                   "updated_only_native_string_pool_counts": True, "maxima": maxima})
    output = {"status": "PASS", "members": proofs, "changed_pages": len(changes),
              "akb_directory_labels_and_string_pool_preserved": True, "runtime_tested": False}
    save_json(ROOT / "rebuilt_scripts_v0.1.3.json", output)
    save_json(REPORT / "rebuilt_scripts_v0.1.3.json", output)
    archive.f.close()


def build_cpk():
    script_proof = load(ROOT / "rebuilt_scripts_v0.1.3.json")
    assert script_proof["status"] == "PASS"
    cpk_builder.PACKED = ROOT / "packed_scripts"
    cpk_builder.PACKED.mkdir(exist_ok=True)
    proofs = []
    for r in script_proof["members"]:
        proofs.append(cpk_builder.pack_member((r["id"], r["path"])))
    helper = load_cpk()
    source = helper.CPK(str(SOURCE_CPK))
    source_bytes = SOURCE_CPK.read_bytes()
    assert sha256(source_bytes) == load(REPORT / "cpk_rebuild_proof_v0.1.2.json")["target_sha256"]
    h = source.hdr
    by_id = {r["id"]: r for r in source.entries}
    changed = {r["id"] for r in proofs}
    free = cpk_builder.merge_regions((by_id[i]["offset"], helper.align(by_id[i]["offset"] + by_id[i]["FileSize"], 2048)) for i in changed)
    untouched = [r for r in source.entries if r["id"] not in changed]
    assert all(end <= e["offset"] or start >= e["offset"] + e["FileSize"] for start, end in free for e in untouched)
    append = h["EtocOffset"]
    ledger = []
    for r in sorted(proofs, key=lambda r: (-r["packed_size"], r["id"])):
        size = helper.align(r["packed_size"], 2048)
        options = [(end - start, n) for n, (start, end) in enumerate(free) if end - start >= size]
        if options:
            _, n = min(options)
            at = free[n][0]
            free[n][0] += size
        else:
            at = append
            append += size
        ledger.append({**r, "name": by_id[r["id"]]["name"], "offset": at})
    etoc = max(append, h["EtocOffset"])
    out = bytearray(source_bytes[:h["EtocOffset"]])
    out.extend(bytes(etoc - len(out)))
    out.extend(source_bytes[h["EtocOffset"]:])
    new_by_id = {r["id"]: r for r in ledger}
    for r in ledger:
        payload = Path(r["packed_path"]).read_bytes()
        out[r["offset"]:r["offset"] + len(payload)] = payload
    toc_changes = []
    for index, old in enumerate(source.entries):
        if old["id"] in changed:
            new = new_by_id[old["id"]]
            toc_changes.extend([(index, "FileSize", old["FileSize"], new["packed_size"]),
                                (index, "ExtractSize", old["ExtractSize"], new["raw_size"]),
                                (index, "FileOffset", source.toc.rows[index]["FileOffset"], new["offset"] - h["TocOffset"])])
    at, size = h["TocOffset"], h["TocSize"]
    out[at:at + size] = cpk_builder.edit_utf(source_bytes[at:at + size], toc_changes)
    raw_sum = sum(new_by_id[e["id"]]["raw_size"] if e["id"] in changed else e["ExtractSize"] for e in source.entries)
    packed_sum = sum(new_by_id[e["id"]]["packed_size"] if e["id"] in changed else e["FileSize"] for e in source.entries)
    out[:h["TocOffset"]] = cpk_builder.edit_utf(source_bytes[:h["TocOffset"]], [
        (0, "EtocOffset", h["EtocOffset"], etoc), (0, "ContentSize", h["ContentSize"], etoc - h["ContentOffset"]),
        (0, "EnabledPackedSize", h["EnabledPackedSize"], 2 * raw_sum),
        (0, "EnabledDataSize", h["EnabledDataSize"], raw_sum + packed_sum)])
    TARGET_CPK.parent.mkdir(parents=True, exist_ok=True)
    if TARGET_CPK.exists():
        assert TARGET_CPK.read_bytes() == out
    else:
        TARGET_CPK.write_bytes(out)
    target = helper.CPK(str(TARGET_CPK))
    spans = []
    unchanged = 0
    for old, new in zip(source.entries, target.entries):
        assert (old["id"], old["name"]) == (new["id"], new["name"])
        spans.append((new["offset"], new["offset"] + new["FileSize"]))
        if new["id"] in changed:
            assert sha256(target.raw(new)) == new_by_id[new["id"]]["raw_sha256"]
        else:
            assert old == new
            assert out[new["offset"]:new["offset"] + new["FileSize"]] == source_bytes[old["offset"]:old["offset"] + old["FileSize"]]
            unchanged += 1
    spans.sort()
    assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:]))
    result = {"status": "PASS", "version": "0.1.3", "source_sha256": sha256(source_bytes), "target_sha256": sha256(out),
              "source_size": len(source_bytes), "target_size": len(out), "changed_scripts": len(changed),
              "unchanged_members": unchanged, "members": ledger, "all_18_font_packed_streams_and_offsets_exact": True,
              "all_images_and_other_non_script_members_exact": True, "runtime_tested": False}
    save_json(ROOT / "cpk_rebuild_proof_v0.1.3.json", result)
    save_json(REPORT / "cpk_rebuild_proof_v0.1.3.json", result)
    source.f.close()
    target.f.close()
    progress(f"v0.1.3 CPK已回读：{len(changed)}份脚本仅调整软换行，其余{unchanged}成员（含18字库/全部图片）打包字节和偏移完全保持。")


def build_pgd():
    from hyakki_build_pgd import rebuild, verify
    target = ROOT / "replacements/PSP_GAME/INSDIR/DATA0.DNS"
    if not target.exists():
        rebuild(WORK / "iso_extract/DATA0.DNS", TARGET_CPK, target, False)
    proof = verify(target, TARGET_CPK)
    independent = ROOT / "pgd_independent"
    independent.mkdir(exist_ok=True)
    linked = independent / "DATA0.v0.1.3.DNS"
    if not linked.exists():
        os.link(target, linked)
    else:
        assert linked.read_bytes() == target.read_bytes()
    decoded = linked.with_name(linked.name + ".decrypt")
    if not decoded.exists():
        result = subprocess.run([r"INPUT_PATH", linked.name], cwd=independent, capture_output=True, check=True)
        (independent / "decode.log").write_bytes(result.stdout + result.stderr)
    assert decoded.read_bytes() == TARGET_CPK.read_bytes()
    output = {"status": "PASS", "rebuilt": proof, "independent_c_decryption_exact": True,
              "disc_cpk_and_install_plaintext_identical": True, "runtime_tested": False}
    save_json(ROOT / "pgd_rebuild_proof_v0.1.3.json", output)
    save_json(REPORT / "pgd_rebuild_proof_v0.1.3.json", output)
    progress(f"v0.1.3安装缓存全{proof['authenticated_blocks']}块认证、明文及独立C解密回读通过。")


def verify_toc():
    from hyakki_resource_cpu import add_memcpy
    helper = load_cpk()
    archive = helper.CPK(str(TARGET_CPK))
    raw = bytes(archive.toc.raw[:archive.toc.table_size + 8])
    cpu = NativeCPU((ROOT / "translated_EBOOT.v0.1.3.elf").read_bytes()[192:])
    add_memcpy(cpu)
    allocator = cpu.alloc(16)
    cpu.write_word(allocator, 0x1D5E8)
    cpu.write_word(allocator + 8, 0x6608)
    src = cpu.alloc(len(raw))
    cpu.uc.mem_write(src, raw)
    handle = cpu.call(0xE5C30, allocator, src, len(raw))
    assert handle
    obj, header, output = cpu.alloc(0x30), cpu.alloc(0x80), cpu.alloc(0x40)
    cpu.uc.mem_write(header + 0x60, (7).to_bytes(2, "little"))
    cpu.write_word(obj + 8, header)
    cpu.write_word(obj, handle)
    cpu.write_word(obj + 4, len(archive.entries))
    for i, entry in enumerate(archive.entries):
        assert cpu.call(0xCAC60, obj, output, i) == 1
        values = cpu.word(output + 8), cpu.word(output + 12), cpu.word(output + 16) | cpu.word(output + 20) << 32
        assert values == (entry["FileSize"], entry["ExtractSize"], entry["offset"])
    result = {"status": "PASS", "cpk_sha256": sha256(TARGET_CPK.read_bytes()),
              "target_elf_sha256": sha256((ROOT / "translated_EBOOT.v0.1.3.elf").read_bytes()),
              "all_final_toc_entries_checked": len(archive.entries), "runtime_tested": False}
    save_json(ROOT / "native_cpk_cpu_proof_v0.1.3.json", result)
    save_json(REPORT / "native_cpk_cpu_proof_v0.1.3.json", result)
    progress("v0.1.3最终CPK全部5077项偏移/压缩大小/解压大小由修订后EBOOT原生UTF与TOC读取函数精确核对。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=("scripts", "cpk", "pgd", "toc"))
    args = parser.parse_args()
    {"scripts": build_scripts, "cpk": build_cpk, "pgd": build_pgd, "toc": verify_toc}[args.step]()
