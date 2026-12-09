# Workflow with progressive disclosure

Read the current row, its exit condition and the linked guide. Load an engine
page only for an unresolved format fact. A resumed run starts at the unfinished
stage, not at a fresh extraction or a complete corpus rescan.

| Stage | Input and action | Exit condition | Read |
|---|---|---|---|
| 1. Recover | User scope, present files, source/version identity and latest evidence | Active baseline and uncertainty list are explicit | [Intake](intake-and-translation.md#recover-state) |
| 2. Discover | Resource references and display consumers; classify keys versus visible fields | Every requested surface has a selector or a recorded gap | [Inventory](intake-and-translation.md#inventory-and-match) and relevant [engine](engine-index.md) |
| 3. Translate | Exact/context-checked donor candidates, direct supplements | Wording and provenance frozen independently of layout | [Translation](intake-and-translation.md#inventory-and-match) |
| 4. Typography | Actual fonts, decoded samples, native geometry and name profiles | Requested preview approved, all required characters and legal cuts checked | [Fonts](fonts.md), then [layout](layout.md) |
| 5. Build | Proven writer and exact native deployment contract | New versioned delta package with complete manifest | [Release](release.md) |
| 6. Read back | Final archive, original inputs and declared invariants | Packaged native resources, untouched bytes and install/restore checks pass | [Verification](verification.md#validation-layers) |
| 7. Close out | Accepted artifact and authorized cleanup scope | Durable evidence and reusable material retained; recycle results recorded | [Closeout](verification.md#closeout) |

## Revision shortcuts

- **Wrap only:** start from accepted wording and native grouping; measure only
  affected consumers and rerun flat-text/token/page comparisons on final bytes.
- **Font only:** freeze text, breaks and unrelated resources. A sample approval
  must identify the exact family, weight, raster and baseline used in production.
- **Packaging/compatibility only:** freeze native target-file hashes. Revise the
  installer/ISO mapping without rerasterizing or re-translating resources.
- **Reported regression:** invalidate only the relevant previous claim; reproduce
  it against the named baseline and change one proven component group at a time.
- **Documentation/cleanup only:** reuse validated output evidence. Do not rebuild
  a missing user-managed release or relaunch unrelated investigation.

Persist a compact checkpoint: source and tool identities, accepted inputs,
unfinished questions, changed outputs, last passing checks and their scope.
Prefer existing row maps, manifests and normalized exports over repeated scans.
Stop a hypothesis when evidence disproves it; an unexplained screenshot is an
open observation, not permission for broader mutation.
