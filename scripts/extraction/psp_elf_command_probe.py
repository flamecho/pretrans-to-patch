import argparse
import json
import struct
import sys
from pathlib import Path


def load_sections(elf_path, dependency_dir=None):
    if dependency_dir:
        sys.path.insert(0, str(Path(dependency_dir).resolve()))
    from elftools.elf.elffile import ELFFile

    with Path(elf_path).open("rb") as stream:
        elf = ELFFile(stream)
        return [
            {
                "name": section.name,
                "address": section["sh_addr"],
                "offset": section["sh_offset"],
                "size": section["sh_size"],
                "data": section.data(),
                "flags": section["sh_flags"],
            }
            for section in elf.iter_sections()
            if section["sh_type"] != "SHT_NOBITS"
        ]


def main():
    parser = argparse.ArgumentParser(
        description="Read-only PSP ELF section, address, and string-reference probe."
    )
    parser.add_argument("--elf", type=Path, help="Explicit ELF input path")
    parser.add_argument(
        "--dependency-dir",
        type=Path,
        help="Optional directory containing pyelftools and capstone",
    )
    parser.add_argument("--address", type=lambda value: int(value, 0))
    parser.add_argument("--size", type=lambda value: int(value, 0), default=0x180)
    parser.add_argument("--xref", type=lambda value: int(value, 0))
    parser.add_argument("--string", action="append", default=[])
    parser.add_argument("--describe", action="store_true")
    args = parser.parse_args()
    if args.describe:
        print(
            "Read-only MIPS32 little-endian ELF probe. Requires explicit --elf. "
            "Optional --address disassembles a virtual-address range; --xref finds "
            "nearby upper/lower address construction; repeat --string to locate "
            "NUL-terminated string references. It does not infer runtime behavior, "
            "click boundaries, or command semantics from identifiers."
        )
        return
    if args.elf is None:
        parser.error("--elf is required unless --describe is used")

    sections = load_sections(args.elf, args.dependency_dir)
    from capstone import CS_ARCH_MIPS, CS_MODE_LITTLE_ENDIAN, CS_MODE_MIPS32, Cs

    disassembler = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    if args.xref is not None:
        for section in sections:
            if not section["flags"] & 4:
                continue
            data = section["data"]
            word_count = len(data) // 4
            words = struct.unpack("<" + "I" * word_count, data[:word_count * 4])
            for index, word in enumerate(words):
                if word >> 26 != 15:
                    continue
                upper_register = word >> 16 & 31
                upper = (word & 0xffff) << 16
                for following_index in range(index + 1, min(index + 9, word_count)):
                    following = words[following_index]
                    operation = following >> 26
                    if following >> 21 & 31 != upper_register or operation not in (9, 13, 35, 43):
                        continue
                    lower = following & 0xffff
                    if operation != 13 and lower & 0x8000:
                        lower -= 0x10000
                    if (upper + lower) & 0xffffffff == args.xref:
                        start = max(0, index * 4 - 16)
                        end = min(len(data), following_index * 4 + 24)
                        for instruction in disassembler.disasm(data[start:end], section["address"] + start):
                            print(f"{instruction.address:08x} {instruction.mnemonic:10} {instruction.op_str}")
        return
    if args.address is not None:
        for section in sections:
            offset = args.address - section["address"]
            if 0 <= offset < section["size"] and section["flags"] & 2:
                for instruction in disassembler.disasm(
                    section["data"][offset:offset + args.size], args.address
                ):
                    print(f"{instruction.address:08x} {instruction.mnemonic:10} {instruction.op_str}")
                return
        raise SystemExit("Address outside mapped sections")

    strings = args.string or ["BR", "MESSAGE", "/MESSAGE", "WAIT", "CLEARMESSAGE", "WINDOW", "TIME", "KEY"]
    print(json.dumps(
        [{key: value for key, value in section.items() if key != "data"} for section in sections],
        indent=2,
    ))
    for text in strings:
        needle = text.encode("ascii") + b"\x00"
        matches = []
        for section in sections:
            cursor = 0
            while True:
                offset = section["data"].find(needle, cursor)
                if offset < 0:
                    break
                cursor = offset + 1
                if offset and section["data"][offset - 1] != 0:
                    continue
                address = section["address"] + offset
                references = []
                for candidate in sections:
                    data = candidate["data"]
                    for reference in range(0, len(data) - 3, 4):
                        if struct.unpack_from("<I", data, reference)[0] == address:
                            references.append({
                                "section": candidate["name"],
                                "address": candidate["address"] + reference,
                            })
                matches.append({"section": section["name"], "address": address, "references": references})
        print(json.dumps({"string": text, "matches": matches}))


if __name__ == "__main__":
    main()
