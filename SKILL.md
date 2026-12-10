---
name: pretrans-to-patch
description: >
  Extract Japanese VN/AVG text from game resources and turn reviewed translations
  into a Chinese patch for the requested native platform. Use for extraction-only
  tasks, bytecode/display analysis, translation reuse, missing UI, fonts, semantic
  layout, native patch construction and release verification.
metadata:
  version: "2.0.0"
---

# Pretrans to Patch

Start from the latest verified state. Select extraction-only, full localization,
or the requested revision; read only the current stage and relevant format.
Extraction is built in. Do not require a separate extraction skill or expand an
extraction request into translation/build work.

## Start here

1. Establish source/version identity, requested platform, visible-text scope,
   output mode, latest report and accepted baseline. Preserve original inputs.
2. Use [the workflow](references/workflow.md) to enter the first unfinished stage.
   For raw resources start with [extraction](references/extraction.md); for
   validated records continue with [translation](references/intake-and-translation.md).
3. Select readers by signatures and actual field/display contracts in
   [engine routing](references/engine-index.md). An archive, extension, platform
   or related game does not prove a script dialect or a compatible writer.
4. Select [extraction helpers](scripts/extraction/index.md) or
   [patch helpers](references/reusable-assets.md) by their explicit contracts.
   Reuse passed evidence only while its inputs and assumptions still hold.

## Essential contracts

- Honor current user scope. Cover dialogue, choices, names/defaults, glossary,
  menus and system prompts when requested; a narrative reading preset must not
  exclude UI from a full patch. Media text requires its own agreed scope.
- Preserve source selectors, raw-byte identity, typed controls, branch/voice/
  resource keys, dynamic names and true clicks/pages. Reading TXT and expanded
  default names are derived views, never lossless patch input. See
  [the handoff](references/extraction/handoff.md).
- Reuse donor translations only after context/provenance checks; directly
  translate gaps with the current model. Do not call translation services or
  other model APIs. Freeze wording before wrap-only work.
- Establish active fonts and renderer geometry before layout. Honor requested
  preview approval, use real native glyph samples and report missing characters.
  Change only proven soft breaks; preserve flat wording and ordered native
  identity. Do not split phrases merely to balance line lengths.
- A reader/exporter is not a native writer. Establish source/no-op recovery,
  extents, references, allocation, compression and deployment before building.
  Deliver intended patch deltas and reopen the sealed package for verification.
- Separate static/CPU, patcher and actual game-runtime evidence. Follow runtime
  restrictions and report untested runtime explicitly. Retain original inputs,
  accepted releases and reusable source. Archive before authorized recycling;
  never use a permanent-delete fallback.

## Read only the relevant guide

| Current need | Guide |
|---|---|
| Raw source, unpacking, bytecode, decoding, clicks or source text | [Extraction](references/extraction.md) |
| Record-to-translation identity and coverage | [Handoff](references/extraction/handoff.md), [translation](references/intake-and-translation.md) |
| Font choice, native glyphs or missing characters | [Fonts](references/fonts.md) |
| Semantic soft breaks and dynamic-name widths | [Layout](references/layout.md) |
| Native writer, package, deployment or compatibility | [Release](references/release.md) |
| Failure diagnosis, acceptance, archiving or cleanup | [Verification](references/verification.md) |
| Format-specific fact | [Engine routing](references/engine-index.md) |
| External packages/tools and acquisition | [Dependencies](references/dependencies.md) |

Use [project intake](templates/project-intake.md), [translation provenance](templates/provenance.csv),
[patch manifest](templates/patch-manifest.json) and [acceptance report](templates/acceptance-report.md).
Extraction-only tasks can use the [extraction report](templates/extraction/extraction-report.md)
and [record example](templates/extraction/extraction-record.json).
Preserve a compact project checkpoint rather than repeatedly rescanning inputs.
