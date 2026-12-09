# Bounded native resource rewriting

## Establish the contract

Validate signature, header, byte order, length units, padding, terminators, table
closure and enclosing extents. Parse with typed records through the final byte;
never recover from unknown opcodes by scanning for a familiar one. Preserve
empty records, duplicate IDs and source anomalies with an explicit reason.

Inventory absolute/relative, code/data, export/global and external cached
references. Do not relocate every plausible integer. If an affected class is
unknown, leave the layout unchanged until the reader is proved. Encoded byte
capacity includes terminators, length fields and native buffer guards; Unicode
character count is not a substitute.

## Rewrite and prove preservation

Assert original bytes before changing a selected field. Prefer append-only pools
with stable active IDs when the reader supports them, preserving old strings and
unrelated bytes. For relocated records update only proved fields and lengths.
Reparse, compare reference topology and reverse declared changes to reconstruct
the source byte-for-byte. An inverse check complements independent parsing; two
uses of the same faulty writer can agree.

Native streaming order can be stricter than random-access decompression. Verify
index order, aliases, overlapping owned regions, alignment relative to the actual
container base and any embedded directory/cache. Compare untouched compressed
streams as well as decompressed data. Validate compressed EOF and exact input/
output consumption, not only an early correct-looking string.

## Code patches and CPU checks

Lock executable source, architecture, segment layout, build identity and loader
address-to-file conversion. Never infer a code cave from zero bytes; establish
memory permissions, actual ownership, initialization and available size. Preserve
registers, original fallbacks, reentry and relocation behavior at nonzero bases.
An initialized segment is not wholly BSS.

Reconstruct final IPS/IPS32 from the package using an explicit address bias.
Check every record, overlap and image bound before disassembly or CPU probes.
Describe exact executed instructions, memory limits, imported-function stubs and
negative controls. Preserve native token initialization, allocation, GC and async
contracts. CPU evidence never claims a GPU or game runtime result.

[Extent audit](../../scripts/audit_native_extents.py),
[fixed-layout proof](../../scripts/verify_fixed_layout.py), and the guarded
[IPS](../../scripts/_lib/ips_patch.py)/[IPS32](../../scripts/_lib/ips32_patch.py)
readers operate on explicit contracts and do not infer those facts for a caller.
