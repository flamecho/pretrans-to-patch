"""Fire-specific native reconstruction; originals and sibling releases stay read-only."""
from pathlib import Path
from datetime import datetime
import argparse
import hashlib
import json
import struct
import subprocess
import sys

WORK = Path(__file__).resolve().parents[1]
REPORT = Path(r"INPUT_PATH")
OWN = REPORT / "agent_native"
OUT = WORK / "build/native"
SOURCE_ELF = "64acae742577926904474847819cf619f45f7350d5c7f2b35f6c2908d74df827"
SOURCE_DATA = "4c5bc93ca835610d740a86801c903947b90c42fac292eef2077b01ab270bd3bd"


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def save(name, value):
    (OWN / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def progress(text):
    line = f"\n- {datetime.now().astimezone().isoformat(timespec='seconds')} [Solomon 火 原生] {text}\n"
    for p in (OWN / "progress.md", REPORT / "进度.md", Path(r"INPUT_PATH")):
        with p.open("a", encoding="utf-8") as stream:
            stream.write(line)


def write(path, blob):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() != blob:
        old = path.read_bytes()
        history = path.parent / "history"
        history.mkdir(exist_ok=True)
        archive = history / (path.name + "." + sha(old)[:16])
        if not archive.exists():
            archive.write_bytes(old)
    if not path.exists() or path.read_bytes() != blob:
        path.write_bytes(blob)


def align(number, size=64):
    return (number + size - 1) // size * size


def headers(blob):
    po, so = struct.unpack_from("<II", blob, 28)
    ps, pn, ss, sn, _ = struct.unpack_from("<5H", blob, 42)
    return po, so, ps, ss, [struct.unpack_from("<8I", blob, po+i*ps) for i in range(pn)], [struct.unpack_from("<10I", blob, so+i*ss) for i in range(sn)]


def encoding(mapping, text):
    return b"".join(c.encode("ascii") if c in "\r\n\t" else bytes.fromhex(mapping[c]["bytes"]) for c in text)


def patch_pair(image, old, high, low, expected, target):
    h, l = struct.unpack_from("<I", old, 192+high)[0], struct.unpack_from("<I", old, 192+low)[0]
    assert (h, l) == expected, (hex(high), hex(h), hex(l))
    assert h >> 26 == 15 and l >> 26 == 9
    nh, nl = h & 0xffff0000 | ((target + 0x8000) >> 16), l & 0xffff0000 | (target & 65535)
    struct.pack_into("<I", image, 192+high, nh)
    struct.pack_into("<I", image, 192+low, nl)
    return {"high_va": high, "low_va": low, "old_high": h, "old_low": l, "new_high": nh, "new_low": nl, "pool_relative_target": target}


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    original = (WORK / "original/EBOOT.elf").read_bytes()
    assert sha(original) == SOURCE_ELF
    po, so, ps, ss, ph, sections = headers(original)
    assert ph[0][1] == 192 and ph[1][4:] == (604, 743769, 6, 64)
    mapping = json.loads((REPORT / "glyph-map.json").read_text(encoding="utf-8"))
    font = json.loads((REPORT / "font-build.json").read_text(encoding="utf-8"))
    listing = (WORK / "build/font/glyph-list.bin").read_bytes()
    assert len(listing) == 4855 and listing[-1:] == b"\0" and b"\n" not in listing
    count = (len(listing)-1)//2
    assert count == 2427 == font["main_glyphs"]
    main = (WORK / "build/font/main.tx").read_bytes()
    half = (WORK / "build/font/ascii.tx").read_bytes()
    jis = (WORK / "build/font/jis-unicode.bin").read_bytes()
    assert len(main) == 518400 and len(half) == 15616 and len(jis) == 131072
    assert sha(main) == "b24a2e8d540e28ea4ac39a90fb612cd21e2ea686d279a41802d853573c144470"
    raw_original = next((WORK / "members").glob("00001_*")).read_bytes()
    assert sha(raw_original) == "e43923a182a7eab96501cd1dedab61846f72356ef710f96b5922c04e18ca3e8c"
    raw = bytearray(raw_original)
    relocated = []
    for label, offset, size in (("half_font", 0x80100, 15616), ("font_symbol_texture", 0x83e00, 11456), ("ui_texture", 0x86ac0, 131776)):
        raw += bytes(align(len(raw)) - len(raw))
        replacement = half if label == "half_font" else raw_original[offset:offset+size]
        assert len(replacement) == size
        relocated.append({"label": label, "old_offset": offset, "new_offset": len(raw), "size": size,
                          "original_sha256": sha(raw_original[offset:offset+size]), "sha256": sha(replacement)})
        raw += replacement
    map_offset = align(len(raw))
    raw += bytes(map_offset-len(raw)) + listing
    assert len(raw) <= 0x1a6000
    raw[:131072] = jis
    raw[0x20000:0x20000+len(main)] = main
    assert raw[131072:0x20000] == raw_original[131072:0x20000]
    assert raw[0x20000+len(main):len(raw_original)] == raw_original[0x20000+len(main):]
    write(OUT / "common.raw.bin", bytes(raw))

    image = bytearray(original)
    relocated_by = {r["old_offset"]: r for r in relocated}
    pairs = ((0x398,0x39c,(0x3c0400b1,0x2484a100),0x80100),
             (0x3c0,0x3c4,(0x3c0400b1,0x2484de00),0x83e00),
             (0x6c48,0x6c50,(0x3c0600b1,0x24c6de00),0x83e00),
             (0x1670c,0x16714,(0x3c0600b1,0x24c60ac0),0x86ac0),
             (0x17340,0x17348,(0x3c0600b1,0x24c60ac0),0x86ac0),
             (0x21220,0x21228,(0x3c0600b1,0x24c60ac0),0x86ac0),
             (0x21538,0x21540,(0x3c0600b1,0x24c60ac0),0x86ac0))
    code_changes = [patch_pair(image, original, a,b,e,0xa8a000+relocated_by[k]["new_offset"]) for a,b,e,k in pairs]

    # In-place initialization avoids materializing 743KB of original BSS in
    # an uncompressed EBOOT. All aliases remain in the native loaded resource.
    target = 0xa8a000 + map_offset
    changes = {
        0x308:(0x3c050008,0x34070012),   # a3=18, replaces old count high half
        0x30c:(0x8ca6d5c0,0x34060000|count),
        0x320:(0x3c07000c,0x3c02000c),  # aux pointer high uses free v0
        0x324:(0x24e823c4,0x244823c4),
        0x33c:(0x3c050008,0x8e454a54),  # a1=manager (s2's existing relocated high)
        0x344:(0x3c0a0008,0x3c0a0000|((target+0x8000)>>16)),
        0x348:(0x3c0b0008,0x8ca50000),  # a1=manager.word0, main allocation base
        0x34c:(0x34070012,0x254a0000|(target&65535)),
        0x350:(0x24a5c6b0,0x00aa2821),  # a1 += pool-relative map offset
        0x358:(0x254ad6d0,0x250a010c),  # widths = relocated half keys +0x10c
        0x360:(0x256bd752,0x250b018e),  # x positions = keys +0x18e (delay slot)
    }
    for pc, (before, after) in changes.items():
        assert struct.unpack_from("<I", original, 192+pc)[0] == before, hex(pc)
        struct.pack_into("<I", image, 192+pc, after)
        code_changes.append({"va":pc,"old_word":before,"new_word":after})

    # Validate typed data references into owned UI slots. The old empty-string
    # label0x829E4 occupies row2's padding and must remain an empty name entry.
    reloc_header = ph[2]
    original_relocations = [struct.unpack_from("<II", original, reloc_header[1]+i) for i in range(0,reloc_header[4],8)]
    pointer_refs = []
    for offset, info in original_relocations:
        seg = info >> 8 & 255
        if info & 255 == 2 and info >> 16 & 255 == 0 and seg <= 1:
            at = ph[seg][1]+offset
            pointer_refs.append((struct.unpack_from("<I", original, at)[0],at,offset,info))
    rows = json.loads((REPORT / "translation-frozen.json").read_text(encoding="utf-8"))
    rows = [r for r in rows if r["kind"] == "compiled_ui"]
    ui_audit, blank_refs = [], []
    for row in rows:
        start, end = row["address"], row["owned_until"]
        source = row["source"].encode("cp932")
        assert original[192+start:192+start+len(source)+1] == source+b"\0"
        assert not any(original[192+start+len(source):192+end])
        encoded = encoding(mapping,row["target_frozen"])+b"\0"
        assert len(encoded) <= end-start, (row["index"],row["target_frozen"],len(encoded),end-start)
        interior = [(value,at,offset,info) for value,at,offset,info in pointer_refs if start<value<end]
        for value,at,offset,info in interior:
            assert row["index"] == 2 and value == 0x829e4 and original[192+value] == 0
            replacement = start + len(encoded)-1
            struct.pack_into("<I", image, at, replacement)
            blank_refs.append({"file_offset":at,"location_va":offset,"original":value,"replacement":replacement,"relocation_info":info})
        image[192+start:192+end] = encoded+bytes(end-start-len(encoded))
        ui_audit.append({"index":row["index"],"address":start,"capacity":end-start,"encoded_bytes_including_nul":len(encoded),"target":row["target_frozen"],"interior_empty_references":len(interior)})
    assert len(blank_refs) == 28
    # The actual dynamic-name reader consumes this separate literal template.
    template = 0xb5858
    expected = "『リリー』".encode("cp932")+b"\0"
    assert original[192+template:192+template+len(expected)] == expected
    assert original[192+template+len(expected):192+template+12] == b"\0"
    template_bytes = encoding(mapping,"『莉莉』")+b"\0"
    assert len(template_bytes) <= 12
    image[192+template:192+template+12] = template_bytes+bytes(12-len(template_bytes))

    # Remove obsolete relocations physically and compact only their own
    # section/PH; retain total ELF length and every unrelated section byte.
    removed = {0x308:0x5,0x30c:0x6,0x350:0x6,0x344:0x5,0x358:0x6,0x348:0x5,0x360:0x6}
    seen_removed, changed_relocs, active = {}, [], []
    cursor = reloc_header[1]
    for i, sec in sorted(enumerate(sections),key=lambda pair:pair[1][4]):
        if sec[1] != 0x700000a0:
            continue
        old_records = [struct.unpack_from("<II",original,sec[4]+j) for j in range(0,sec[5],8)]
        new_records = []
        for offset,info in old_records:
            if offset in removed and info == removed[offset]:
                assert offset not in seen_removed
                seen_removed[offset]=info
                continue
            if offset == 0x33c and info == 0x5:
                changed_relocs.append({"offset":offset,"old_info":info,"new_info":0x10006})
                info = 0x10006
            new_records.append((offset,info))
        blob = b"".join(struct.pack("<II",*r) for r in new_records)
        image[cursor:cursor+len(blob)] = blob
        struct.pack_into("<II", image, so+i*ss+16, cursor,len(blob))
        active.extend(new_records)
        cursor += len(blob)
    assert seen_removed == removed and len(changed_relocs)==1
    assert cursor-reloc_header[1] == reloc_header[4]-7*8
    struct.pack_into("<I",image,po+2*ps+16,cursor-reloc_header[1])
    assert len(image)==len(original)
    write(OUT / "EBOOT.edited.elf",bytes(image))
    write(OUT / "EBOOT.header-template.bin",(WORK / "original/PSP_GAME/SYSDIR/EBOOT.BIN").read_bytes())
    tools=Path(r"INPUT_PATH")
    signer=tools/"sign_eboot_local.exe"
    provenance=json.loads((tools/"encryptor_provenance.json").read_text(encoding="utf-8"))
    assert sha(signer.read_bytes())==provenance["tool_sha256"]
    subprocess.run([str(signer),str(OUT/"EBOOT.header-template.bin"),str(OUT/"EBOOT.edited.elf"),str(OUT/"EBOOT.BIN")],check=True,capture_output=True,timeout=60,cwd=OUT)
    encrypted=(OUT/"EBOOT.BIN").read_bytes()
    retail=(WORK/"original/PSP_GAME/SYSDIR/EBOOT.BIN").read_bytes()
    assert len(encrypted)==len(retail)==937552 and encrypted[:0x80]==retail[:0x80]
    decryptor=Path(r"INPUT_PATH")
    subprocess.run([str(decryptor),"-o",str(OUT/"EBOOT.readback.elf"),str(OUT/"EBOOT.BIN")],check=True,capture_output=True,timeout=60)
    assert (OUT/"EBOOT.readback.elf").read_bytes()==bytes(image)

    source=(WORK/"original/PSP_GAME/USRDIR/DATA.DAT").read_bytes()
    assert sha(source)==SOURCE_DATA
    inventory=json.loads((REPORT/"resource-inventory.json").read_text(encoding="utf-8"))
    members={1:bytes(raw),332:(WORK/"build/text/pct_mess.dat").read_bytes()}
    by_index={r["index"]:r for r in inventory["entries"]}
    first, duplicate = by_index[127],by_index[131]
    assert first["size"]==duplicate["size"]==131776
    assert first["sha256"]==duplicate["sha256"]
    assert source[first["offset"]:first["offset"]+first["size"]] == source[duplicate["offset"]:duplicate["offset"]+duplicate["size"]]
    assert source[first["offset"]:first["offset"]+8] == b"xt.\x0000.1"
    result=bytearray(source[:0x15000])
    written_offsets={}
    for row in inventory["entries"]:
        if row["offset"]==0 and row["size"]==0:
            continue
        if row["index"]==131:
            # Both logical image IDs retain byte-identical native TX data.
            # Sharing this exact copy preserves2048-byte sector addressing
            # and creates sufficient room without changing any media bytes.
            struct.pack_into("<II",result,131*8,written_offsets[127],row["size"])
            written_offsets[131]=written_offsets[127]
            continue
        result += bytes(align(len(result),2048)-len(result))
        part=members.get(row["index"],source[row["offset"]:row["offset"]+row["size"]])
        written_offsets[row["index"]]=len(result)
        struct.pack_into("<II",result,row["index"]*8,len(result),len(part))
        result += part
    result += bytes(align(len(result),2048)-len(result))
    used=len(result)
    if used>len(source):
        save("data-capacity-block.json",{"required":used,"original":len(source),"over":used-len(source),"alignment":2048,"native_elf_built":True})
        raise RuntimeError(f"DATA size guard: {used}>{len(source)}; native reader alignment contract must be proved before another layout")
    result += source[len(result):]
    assert len(result)==len(source)
    write(OUT/"DATA.DAT",bytes(result))
    build={"disc_id":"ULJM06200","data_source_size":len(source),"data_used_prefix":used,"data_output_size":len(result),"data_sha256":sha(result),"changed_members":[1,332],
           "eboot_elf_sha256":sha(image),"eboot_sha256":sha(encrypted),"eboot_size":len(encrypted),"elf_length_preserved":True,"old_segment1_memsz":ph[1][5],"new_segment1_memsz":ph[1][5],"segment1_initialized_bytes":ph[1][4],"new_psp_bss_size":ph[1][5]-ph[1][4],
           "index_buffer":{"kind":"native resource pointer, no allocated index buffer","raw1_offset":map_offset,"pool_relative_offset":target,"bytes":len(listing)},"code_changes":code_changes,"relocations_preserved":False,"relocation_change_policy":"Remove7 obsolete type5/6 records, replace map-HI with global-manager LO6, compact SHT/PH relocation extent without changing ELF length; all remaining records preserved in order.","removed_relocations":[{"offset":k,"info":v} for k,v in removed.items()],"changed_relocations":changed_relocs,"relocation_count":len(active),
           "crypto_tool_sha256":sha(signer.read_bytes()),"eboot_decrypted_readback_exact":True,"raw1_original_bytes":len(raw_original),"raw1_bytes":len(raw),"raw1_sha256":sha(raw),"raw1_main_offset":0x20000,"raw1_new_main_bytes":len(main),"raw1_relocated_parts":relocated,"raw1_map_offset":map_offset,"raw1_map_bytes":len(listing),"raw1_prefix_outside_jis_main_unchanged":True,"raw1_capacity":0x1a6000,"raw1_spare_bytes":0x1a6000-len(raw),"empty_string_redirects":blank_refs,"ui_rows":len(ui_audit),"ui_slot_audit":ui_audit,"name_template":{"address":template,"bytes":template_bytes.hex(),"target":"『莉莉』"},"archive_member_alignment":2048,"exact_duplicate_storage_aliases":[{"member":131,"stored_with_member":127,"size":131776,"sha256":first["sha256"],"both_logical_payloads_unchanged":True}],"runtime_tested":False,"unchanged_disc_module":"Original libccc.prx byte-identical; raw1 JIS->Unicode table supplies final CP932 aliases."}
    build["archive_alias_members"]=[{"member":131,"source_member":127,"old_offset":duplicate["offset"],"new_offset":written_offsets[127],"size":131776,"sha256":first["sha256"]}]
    save("resource-build.json",build)
    (REPORT/"resource-build.json").write_text(json.dumps(build,ensure_ascii=False,indent=2),encoding="utf-8")
    progress(f"原生资源完成：DATA仅1/332两成员改变；字库2427字原生4页、140编译UI、28空串指针及独立姓名模板同步；ELF长度/原BSS不变，签名后独立解密整ELF一致。")
    print(json.dumps({k:v for k,v in build.items() if k not in ('ui_slot_audit','empty_string_redirects','code_changes')},ensure_ascii=False,indent=2))


if __name__=="__main__":
    build()
