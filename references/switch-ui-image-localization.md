# Optional image-contained UI text

Use only when the current user explicitly includes image text. Identify the
actual texture/layout consumer, state/color/language variants and native archive
references first. Text drawn by a layout is different from lettering baked into
a texture. Keep CGs, logos and decorative art outside scope unless requested.

Inventory relevant UI texture identities and classify their displayed role before
batch decoding. For BNTX inspect format, layers, mips, block-linear geometry and
compressed block footprint separately from encoded block byte size. A BC decoder
does not establish ASTC support. The supplied
[preview decoder](../scripts/preview_switch_bntx.py) is read-only and supports
only its declared subset; it is not a native encoder/rebuilder.

Reconstruct the actual clean background and preserve alpha/edge behavior, palette
or compression and untouched pixels. Do not cover unknown original art with an
opaque rectangle. Test a single representative texture with an independently
decoded rebuild before scaling up. Preserve native directory order, alignment,
texture dimensions and all selection references. A PNG preview cannot replace
final native-resource readback.

Image inventory, decoded sheets and proposed designs are investigation artifacts,
not production edits or proof of coverage. If image work is cancelled, deliver
the retained accepted text-only package; do not rebuild or change its scope.
Archive useful methods privately before any authorized recycling.
