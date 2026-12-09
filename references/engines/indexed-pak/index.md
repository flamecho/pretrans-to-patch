# Anonymous/indexed PAK and native glyph lists

Native archives with indexed/anonymous members plus executable-initialized glyph lookup; derive per-build member identity and code mapping.

## Conditional format checks

- Sibling editions can have different pathname selectors, offset shifts, empty tail slots and legal duplicate extents. Prove alias identity and exact directory mapping, not a uniform index correction guessed from one member.
- Glyph lists may contain line separators and terminators consumed by native initialization, or be contiguous. Verify encoded signed-byte lookup and all real glyph mappings. Duplicate messages/terminal empty records remain distinct.
- Separate initialized ELF data from BSS before donor allocation. Prove buffer size, memory bounds, relocation type/target segment and carry behavior at nonzero bases. Preserve all unrelated relocations.


## Targeted detail

- [psp-native-indexed-font-validation](../../details/psp-delivery.md)
- [psp-growing-members-and-release-validation](../../details/psp-delivery.md)
