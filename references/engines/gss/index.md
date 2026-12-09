# GSS / LSDARC / SCR2–SCR3

LSDARC index/body resource pairs and a proved SCR bytecode dialect; extensions and sibling titles alone are insufficient.

## Conditional format checks

- Verify instruction-size fields, argument selectors and display groups from the native reader. The same script can have a separate two-byte auxiliary consumer with a different escape/byte-count rule.
- A CP932 alias alphabet requires collision checks against every source script/native string use before allocation. Keep raw escape bytes distinct from multibyte characters whose trailing byte has the same numeric value.
- Reconstruct an undocumented accepted alias map from current source/target identity rather than reapplying a historical font builder. Distinguish logical text, encoding aliases, glyph index and display advance.
- Preserve paired resource indexes and archives, native encoded-byte limits, terminators, custom-name storage caps and control boundaries. Font/ruby/sample cells need actual-consumer checks, not only body-atlas coverage.


## Targeted detail

- [takuyo-scr2-patch-workflow](formats.md)
- [takuyo-scr2-baseline-refresh](formats.md)
- [soft-wrap-and-versioned-release](../../layout.md)
