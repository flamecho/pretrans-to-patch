"""用合成SCR3/KUV验证精确跨度、严格解码和失败即停。"""
import hashlib
import struct
import unittest

import inspect_script


def make_kuv(strings, calls):
    descriptor = 100
    pool_base = descriptor + len(strings) * 8
    pool = bytearray()
    table = bytearray()
    for text in strings:
        raw = text.encode("utf-16-le")
        table += struct.pack("<II", len(pool), len(raw))
        pool += raw + b"\0\0"
    code = bytearray(b"\x2e" + bytes(8))
    for indices in calls:
        for index in indices:
            code += b"\x0e" + struct.pack(">I", index)
        code += b"\x2b\x2c" + struct.pack("<H", len(indices) - 1)
    code += b"\x2d"
    header = [0] * 24
    header[:2] = (0xC0DEABC1, int.from_bytes(b"KUV ", "little"))
    header[3], header[4], header[11] = descriptor, len(strings), pool_base
    header[16], header[17] = pool_base, pool_base + len(pool)
    header[18], header[19] = header[17], len(code)
    return struct.pack("<24I", *header) + bytes(4) + table + pool + code


class NativeInspectionTests(unittest.TestCase):
    def test_scr3_exact_text_and_binary_operand_spans(self):
        args = b"\x06\x01\x00\x03" + "合成テスト".encode("cp932") + b"\0"
        raw = b"SCR 3.00" + bytes(8) + struct.pack("<HHH", 0x5A, 6 + len(args), 7) + args
        result = inspect_script.inspect(raw, "scr3")
        record = result["records"][0]
        self.assertEqual(record["arguments"][1]["text"], "合成テスト")
        self.assertEqual(bytes.fromhex(record["span"]["raw_hex"]), raw[16:])
        self.assertEqual(result["source_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(result["consumed_bytes"], len(raw))

    def test_scr3_no_partial_success_or_lossy_decode(self):
        head = b"SCR 3.00" + bytes(8)
        for payload in (b"\x03\x81\0", b"\x09\0", b"\x03a", b"\x01\0"):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                inspect_script.inspect(head + struct.pack("<HHH", 1, 6 + len(payload), 0) + payload, "scr3")
        raw = head + struct.pack("<HHH", 1, 6, 0) + b"\0"
        with self.assertRaises(ValueError):
            inspect_script.inspect(raw, "scr3")
        self.assertEqual(inspect_script.inspect(raw, "scr3", final_nul=True)["tail"]["bytes"], 1)

    def test_kuv_preserves_calls_and_default_macro(self):
        raw = make_kuv(["GuideMess", "${FirstName}#KW追加", "WinClear"], [[1, 0], [2]])
        result = inspect_script.inspect(raw, "kuv")
        self.assertEqual([x["command"] for x in result["records"]], ["GuideMess", "WinClear"])
        self.assertEqual(result["records"][0]["arguments"], ["${FirstName}#KW追加"])
        self.assertEqual(result["strings"][1]["text"], "${FirstName}#KW追加")
        for item in result["strings"]:
            s = item["span"]
            self.assertEqual(bytes.fromhex(s["raw_hex"]), raw[s["start"]:s["end"]])

    def test_kuv_unknown_opcode_and_trailing_data_rejected(self):
        raw = make_kuv(["Return"], [[0]])
        for broken in (raw + b"\0", raw[:-1] + b"\xff"):
            with self.assertRaises(ValueError):
                inspect_script.inspect(broken, "kuv")
        with self.assertRaises(ValueError):
            inspect_script.inspect(raw, "kuv", final_nul=True)


if __name__ == "__main__":
    unittest.main()
