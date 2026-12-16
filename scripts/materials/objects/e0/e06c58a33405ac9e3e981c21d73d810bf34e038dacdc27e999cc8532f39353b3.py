"""Title-scoped ASST directory ordering required by the native stream reader."""
import struct


def asset_nodes(data):
    assert data[:4] == b"SCNE"
    count = struct.unpack_from("<H", data, 32)[0]
    table = struct.unpack_from("<Q", data, 40)[0]
    assert table + count * 8 <= len(data)
    result = []
    for node in struct.unpack_from(f"<{count}Q", data, table):
        assert node + 48 <= len(data) and data[node:node + 5] == b"ASST0"
        compression, alignment = struct.unpack_from("<HH", data, node + 16)
        compressed, decoded = struct.unpack_from("<II", data, node + 20)
        offset, name_pointer = struct.unpack_from("<QQ", data, node + 32)
        length = struct.unpack_from("<H", data, name_pointer)[0]
        name = data[name_pointer + 2:name_pointer + 2 + length].decode("utf-8")
        assert offset + compressed <= len(data)
        result.append({"name": name, "node": node, "offset": offset,
                       "compressed": compressed, "decoded": decoded,
                       "compression": compression, "alignment_exponent": alignment})
    assert len({row["name"] for row in result}) == len(result)
    return result


def stream_contracts(data):
    nodes = asset_nodes(data)
    problems = []
    for index, (left, right) in enumerate(zip(nodes, nodes[1:])):
        if left["offset"] + left["compressed"] > right["offset"]:
            problems.append({"reason": "native_directory_payload_order_reversed",
                             "index": index, "left": left["name"], "right": right["name"],
                             "left_offset": left["offset"], "left_end": left["offset"] + left["compressed"],
                             "right_offset": right["offset"]})
    return {"assets": len(nodes), "issues": problems}


def reorder_encoded_payloads(data):
    """Preserve metadata/table order and exact encoded member bytes; move payloads."""
    nodes = asset_nodes(data)
    start = min(row["offset"] for row in nodes)
    out = bytearray(data[:start])
    for row in nodes:
        position = (len(out) + 15) // 16 * 16
        out.extend(b"\0" * (position - len(out)))
        out.extend(data[row["offset"]:row["offset"] + row["compressed"]])
        struct.pack_into("<Q", out, row["node"] + 32, position)
    result = bytes(out)
    assert not stream_contracts(result)["issues"]
    for old, new in zip(nodes, asset_nodes(result)):
        assert {key: value for key, value in old.items() if key != "offset"} == {
            key: value for key, value in new.items() if key != "offset"}
        assert data[old["offset"]:old["offset"] + old["compressed"]] == result[
            new["offset"]:new["offset"] + new["compressed"]]
    return result
