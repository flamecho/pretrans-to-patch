# Separate display text from execution identity

## Trace each consumer

Make a field table for visible wording, message lookup, speaker identity, voice
ID, resource name, choice destination, stored value and replay state. One field
can serve several roles. A translated field can look correct while a generated
jump misses its label or a voice-existence query clears the saved voice ID.

Follow empty-field fallback logic as well as explicit values. If a missing
target is generated from display text, capture the original generated identity
before translating. Preserve duplicate-label order, native first-match behavior
and disabled entries whose targets are absent. Do not create missing branches.

If a native format cannot separate these values, implement a narrowly proved
display layer or a version-locked adapter. A custom marker protocol needs guards
for unmarked/malformed input, original argument counts and every final consumer;
it is not an engine-wide convention. Never expose internal markers on screen.

## Follow asynchronous and saved state

Inspect voice selection before playback, text formatting, existence checks,
backlog insertion, async resumption and later replay. Correct AudioClip files do
not prove correct keys, and a valid downstream load does not prove the upstream
value was saved. Preserve original missing/unvoiced/custom-name fallbacks.

For defaults and pronouns, separate stored identity from translated labels/body
expansion. Annotated choices can remain distinguishable while their body wording
is the same. Preserve unknown custom values; do not store annotations as data.
An existing save can contain old values or menu IDs; do not silently migrate or
delete it to mask a patch regression.

## Validation

Export normalized records with stable IDs, original/candidate targets, exact
label sequence, extra parameters, enabled state and frozen display. Compare
every selected path and use present/absent/custom/disabled negative controls.
[verify_choice_contract.py](../../scripts/verify_choice_contract.py) checks that
exported contract; it neither discovers native fields nor executes a game.
