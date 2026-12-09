# Unity display conversions and managed state

Internal character names, table keys, flags and resource identities often share
spelling with visible text. Localize only proved display columns/calls. Use an
explicit allowlist and exact aliases; boolean flags on a text getter can control
masking or another state rather than permission to translate.

Choice fallback logic can derive target labels and assignment values from the
visible wording. Preserve original identities with stable row keys, including
dynamic-name contexts. Keep explicit targets/values untouched and unknown rows
on the original path. Do not repair originally disabled/missing routes.

Resource defaults may be masked by profile state. Trace name-panel activation,
Default, confirmation and persistence separately. An exact old default fallback
can be converted without changing arbitrary custom names; avoid blanket save
migration. Translated first-person labels, stored identity and body expansion
must stay separate.

When UI disappears, compare original script timing at the same scene before
restoring it. A source command may intentionally hide it and restore it later.
Do not turn a screenshot difference into a new menu timing policy.

For managed changes identify matching Mono/AOT versions, inspect static IL and
preserve non-target methods, stack joins, exception flow and references. Never
load an untrusted game assembly for execution to inspect it. A source-level
patcher compiling does not prove saved IL or paired native code is valid.

Late display annotations can add previously absent glyphs. Recompute the final
repertoire and append/fill only under the approved font contract, then reparse
the exact saved resources and final package. External assembly inspection/edit
tools are listed in [dependencies](../../dependencies.md), not bundled.
