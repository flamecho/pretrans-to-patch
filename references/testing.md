# Testing the reusable tools

Start with standard-library syntax/document/privacy checks:

```text
python -B -X utf8 tools/validate_public.py
```

For the full synthetic Python suite install the optional packages named in
[dependencies](dependencies.md), then run:

```text
python -B -X utf8 -m unittest discover -s scripts -p "test_*.py"
```

Some adjacent `test_*.py` modules are explicit command-line probes rather than
unittest cases. Inspect `--help`: UF codec/metrics tests can run without a font;
optional raster tests require a separately licensed outline font. Do not copy a
font into this repository. Tests that create fixtures should receive a separate
new work directory when requested. These are synthetic resources, not games.

The PSP template has separate base and opt-in growth tests under
`assets/psp-iso-patcher-template/`. They require pycdlib for independent ISO
fixtures. Windows EXE/GUI passes additionally require Tcl/Tk and PyInstaller,
and are not claimed by a Python-only test run. Use their help and an isolated
work directory. Never launch a game/emulator as a side effect of a helper test.

Behavioral invariants include refusal of malformed references, wrong schema,
unexpected overlap and changed frozen text; inverse/no-op byte identity; font
sample preservation; archive member/hash coverage; and exact choice identity.
Passing these checks establishes only those contracts. Native game readers and
runtime behavior still require the project's independent verification.
