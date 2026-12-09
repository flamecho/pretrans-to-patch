# MES / RES / native bitmap consumers

Custom indexed MES script resources and RES/preload caches; select each observed signature/instruction reader independently.

## Conditional format checks

- Verify script index/address marker bits, command lengths and string encodings. Script bytes and cached preload copies can coexist with an external archive directory embedded elsewhere; all active mirrors must agree after rebuilding.
- System/native strings can mix CP932 and UTF-8 consumers. Default input actions, static cast tables and saved profile values are distinct. A script codec with an unconditional two-byte path may misconsume halfwidth quotes even though other CP932 text looks correct.
- Match bitmap baseline, bearing, width advance and runtime narrow/fullwidth sampling. Do not move punctuation in both pixels and descriptor. Re-rasterization must check all mapped required cells, unknown slots, intentional blanks and separately used UI/GDI fonts.
- Preserve the accepted native-file hashes when revising an ISO wrapper. Recompute physical write spans from the user's current image, including changed segments split across extents. An extracted-file hash does not prove untouched ISO metadata/tails.


## Targeted detail

- [psp-disc-and-patcher-workflow](../../details/psp-delivery.md)
- [psp-file-relative-compatibility-revisions](../../details/psp-delivery.md)
- [native-bitmap-baseline-regressions](../../details/indexed-fonts.md)
- [native-pc-gdi-and-annotation-revisions](../../details/indexed-fonts.md)
