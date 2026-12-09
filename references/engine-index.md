# Engine and format routing

Select by verified signature, complete record schema and actual consumer, not
platform, suffix, vendor or sibling-game resemblance. An archive is often only
the outer layer; route separately to the text and font consumers. Read one
matching engine page, then only its needed detail or case.

| Engine / carrier | Evidence to establish | Read |
|---|---|---|
| Unity / Utage / Naninovel / CSR | Unity serialized files, AssetBundles, Addressables, Mono assemblies or IL2CPP metadata; identify the actual scenario layer separately. | [unity](engines/unity/index.md) |
| STCM2L / GSTL / GBNL / UF | STCM2L signature, typed compiled command records and matching string/font tables; establish three-u32 versus four-u32 variants from bytes. | [stcm2l](engines/stcm2l/index.md) |
| GSS / LSDARC / SCR2–SCR3 | LSDARC index/body resource pairs and a proved SCR bytecode dialect; extensions and sibling titles alone are insufficient. | [gss](engines/gss/index.md) |
| Bezel / SCNE / indexed SCB / Lua | BEA/SCNE and indexed string-bearing SCB resources, possibly paired with Lua, native layouts and BFFNT; verify the exact dialect. | [bezel](engines/bezel/index.md) |
| MES / RES / native bitmap consumers | Custom indexed MES script resources and RES/preload caches; select each observed signature/instruction reader independently. | [mes-res](engines/mes-res/index.md) |
| M2 / PSB / indexed raster resources | Verified PSB/MPSB font/resource metadata plus native bitmap bodies; inspect the actual decoder and external compilation tool contract. | [m2-psb](engines/m2-psb/index.md) |
| SPTHEADER0 / native PC text | Verified XOR/word-addressed SPT pools and typed length-prefixed commands; exact flags and command map must match the supplied build. | [spt](engines/spt/index.md) |
| Lua / Pndr / native outline fonts | A verified Lua-driven ADV layer and its native display/font loaders; compiled Lua version and mixed source encodings are separate facts. | [lua-pndr](engines/lua-pndr/index.md) |
| KAG/TJS with CPK, GIM and PGF | Script/TJS references to scenario text or image nameplates; classify each actual display carrier before editing. | [kag](engines/kag/index.md) |
| PACK / YOX / LFD / GIM | Proved native PACK directory and YOX bytecode with separate bitmap/image font resources; infer no format solely from the suffix. | [yox-pack](engines/yox-pack/index.md) |
| Anonymous/indexed PAK and native glyph lists | Native archives with indexed/anonymous members plus executable-initialized glyph lookup; derive per-build member identity and code mapping. | [indexed-pak](engines/indexed-pak/index.md) |
| LZSS / SCD / BC3 bitmap fonts | Verified compressed wrapper, SCD command/resource directory and BC3 glyph surfaces; the wrapper size and bytecode type require independent proof. | [lzs-scd](engines/lzs-scd/index.md) |
| CZ2 atlas / shared INFO tables | A proved compressed atlas reader and shared glyph INFO map; distinguish codec limits, storage padding and descriptor bounds. | [cz2-info](engines/cz2-info/index.md) |
| Unclassified native formats | Only typography/layout evidence is retained; the available case record does not establish a reusable engine or bytecode schema. | [unclassified](engines/unclassified/index.md) |

An unclassified case remains unclassified until its format is proved. Shared
typography evidence alone does not establish binary compatibility. Platform
deployment is handled separately by [release](release.md).

For initial Switch carrier discovery only, use [the carrier map](engine-index.md).
It supplies candidates rather than proving a writer's compatibility.
