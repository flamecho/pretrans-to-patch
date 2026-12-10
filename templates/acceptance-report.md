# <Game> native Chinese patch <version>

## Artifact

- ZIP:
- Size:
- SHA-256:
- Source platform:
- Requested target platform and native deployment format:
- Title ID or PC executable/build identity:
- Supported source revision(s):
- Build ID(s), if ExeFS patches are included:
- Chosen deployment method (installer / manual copy / native overlay), procedure, required user-owned base files, and rollback:
- `runtime_tested: false` / `true`:
- Artifact disposition (retained here / user confirms intentionally moved):

## Extraction continuity

- Source-set/member/span evidence, reader/parser version and exact dialect:
- Stable selector scheme and lossless records/equivalent evidence:
- Native records included/excluded/unresolved by requested surface:
- Reading rows and segment/whole-page mappings (count separately from native records):
- Controls, dynamic names, native click/page/branch semantics and unknowns:

## Scope and changes

- Text surfaces included: dialogue, choices, dictionary, nameplates, default names, system-prompt popups, and other requested UI:
- Image text excluded and images unmodified:
- Counts by surface:
- Dynamic names/control codes/page boundaries preserved:
- Default-name source/initializer(s), distinction from save/profile state, and `Default` runtime result per field:
- Files/members changed:
- Files/members proven unchanged:
- Translation provenance included at:

## Verification

- [ ] Extraction source hashes/selectors and source-coverage ledger verified; reading projections remain derived.
- [ ] Original source hashes and package identity checked.
- [ ] Final ZIP CRC, duplicate members, and manifest coverage checked.
- [ ] Packaged resources independently read back and parsed.
- [ ] Script/table IDs, references, branches, labels, and click/page boundaries checked.
- [ ] Font mappings, glyph limits, palette/transparency, texture layout, and actual consumer paths checked.
- [ ] Width/line-break calculations use measured native metrics and dynamic-name expansion.
- [ ] Platform-native installation tree, loader behavior, and build identity checked.
- [ ] For PSV/Vita3K EBOOT edits, the packaged file uses the target-accepted container, matches the installed update, and a rebuilt SELF re-extracts byte-for-byte to the intended edited ELF; runtime boot/default behavior is explicitly tested or marked unverified.
- [ ] Manual copy/overwrite releases omit installer scripts; runtime paths and copy whitelist are exact, documentation stays outside the game tree, and isolated backup/copy/restore simulation passes.
- [ ] Evidence referenced by this report is stored at durable paths, not only in temporary work/readback folders.

## Limits and open issues

- Known exclusions:
- Runtime-only items not verified:
- Superseded candidates and retained hashes:
- Temporary outputs moved to Recycle Bin:
- Source inputs, tools, provenance, evidence, and release candidates retained at:
