# STCM and native string-table contracts

Prove the signature and complete command header. Three-u32 STCM2L, four-u32
STCM2L and related STCM2 builds are distinct. Establish data/code/export extents,
argument descriptors, literal ownership and each reference class. Never treat
all low numeric operands as pointers or all Japanese bytes as display fields.

For changed aligned literals update only proved lengths/references, reparse and
invert to exact baseline bytes. Global arrays, export tables and branches can
have different address semantics. In wrap-only work no-op changes and inserted
records need separate same-frame proof. A BODY can itself add a line; grouping
must respect entry/branch targets and mutually exclusive name arguments.

GSTL tables may have 32-bit or 64-bit references; GBNL may use a footer instead
of a header. Verify endian, row stride, column kinds, pool base and alignment.
Keep keys/scalars/resource paths intact; selected display values can append
strings while old Japanese remains deliberately unused. Numeric-only tables
must support a true no-change roundtrip.

Use active references and actual native lookup to audit a settings table. CPU
conversion of all rows proves that path, not resource selection, image labels,
caches or screen drawing. Describe exactly which remaining visual elements are
classified and keep unresolved consumers open.

UF/FU/FFU variants require independent endian/key/range/record/palette/stride
proof. A shared alias map must be collision-free across all faces and native
strings. Encoded-byte glyph lookup can be signed. Test native nonprinting and
input limits independently from fixed text coverage.

Available guarded helpers:
[STCM2L4](../../../scripts/_lib/stcm2l4.py),
[GSTL32](../../../scripts/_lib/gstl32.py),
[GSTL64](../../../scripts/_lib/gstl64.py), and
[GBNL footer](../../../scripts/_lib/gbnl64_footer.py).
They require independent variant selection and do not provide a universal archive
repacker or a complete native patch builder.
