# M2 / PSB / indexed raster resources

Verified PSB/MPSB font/resource metadata plus native bitmap bodies; inspect the actual decoder and external compilation tool contract.

## Conditional format checks

- Different native font slots/sizes and repeated resources can share outlines but retain distinct raster grids. Prove slot use and the complete repeated-resource inventory rather than scaling one preview into every face.
- Compile/reopen the actual PSB/body pair, compare index/texture geometry, CI4 palette interpretation and native baselines. Rasterization, palette quantization, archive rebuilding and EXE packaging are separate checks.
- Acquire PSB tools from their own upstreams; preserve licenses and version records outside the skill. A historical production script containing private paths or format constants is not a portable PSB font builder.


## Targeted detail

- [palette-fixed-cell-font-rasterization](../../details/indexed-fonts.md)
- [psp-iso-patcher-template](../../details/psp-delivery.md)
