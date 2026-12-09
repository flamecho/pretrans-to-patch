# PSP resources and portable ISO patch delivery

## Native resources first

Identify the actual script/font/cache carriers. An install cache can mirror a
different archive from the apparent media pack. Prove authentication, decoded
content, block metadata and native selection before rebuilding. Retain all
required preload copies and embedded external-directory mirrors. Static code
strings can use a different encoding than scenario text.

Preserve the target executable's accepted container, segment compression, import
slots and relocations. An analysis ELF or placeholder BOOT member is not a native
EBOOT. Keep firmware, crypto keys and signing utilities outside this repository.
Acquire appropriate external tools from their upstreams and record versions.

GIM image lettering and PGF outline glyphs are different consumers. Image text
remains excluded unless requested. Preserve index palettes/swizzle/unchanged
pixels and use an independently validated writer. A successful preview decoder
alone does not establish a usable image/font replacement.

## File-relative ISO template

The [template](../../assets/psp-iso-patcher-template/patcher.py) accepts a source
ISO and generates a new output. It checks internal-file identity and maps logical
file offsets to each current image's physical extents. It ships no game payload.
The base builder accepts equal-length replacements; it refuses growth.

1. Produce native replacements with a separate version-locked format adapter.
2. Build a new project from an original image and only the changed internal
   files. The builder creates content-identified compressed XOR segments.
3. Build a Windows EXE in that project with its exact config/payload. Python,
   Tcl/Tk and PyInstaller are external dependencies; see [acquisition](../dependencies.md).
4. Reopen the final EXE and compare embedded members/config/payload identity.
   Exercise that same EXE on isolated synthetic/authorized inputs; verify every
   target native file and all raw bytes outside independently computed writes.
5. Package only the tool, notices, instructions and manifests. Never include a
   complete ISO or unchanged game-resource tree.

```text
python assets/psp-iso-patcher-template/build_payload.py --help
python assets/psp-iso-patcher-template/test_template.py --help
python assets/psp-iso-patcher-template/extensions/file-copy-growth/test_extension.py --help
```

Run commands from the skill root; pass explicit isolated input/output arguments.
No original LBAs, disc IDs, game titles or font constants are configured here.
The simple UI is a reusable starting point, not a private standing requirement.

## Compatibility and opt-in growth

An equivalent ISO can differ in total size, ordering, padding, timestamps or tail.
Compatibility should depend on the proved original internal files, not reference
LBAs or a single whole-image hash. Recompute mappings on every application and
split writes when a changed segment crosses an extent boundary.

For growth, select the separate COPY/ZLIB extension only after establishing
native relocation safety and every owned primary/Joliet alias/length field. Do
not bypass the base builder's guard. Append beyond the actual input end; retain
all unchanged file bytes and arbitrary tails. Validate independent extraction,
raw ownership ranges, both-endian fields and new image metadata.

Positive fixtures should cover reordered/padded layouts, relocated multi-extents
split inside a change, supported supplementary descriptor versions and separate
alias copies. Negative fixtures include corruption, ambiguous/missing members,
unsafe extents, malformed/truncated descriptors, same-path and existing outputs.
Keep generic synthetic checks distinct from testing an actual game's payload.

GUI-only revisions still need payload/core identity and an actual-window check.
Never infer game runtime from a successful GUI generation or CPU decode. If an
observed live frame disagrees with media hashes, record it without asserting an
unproved cache cause or disrupting the user's session.
