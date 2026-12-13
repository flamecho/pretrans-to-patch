$ErrorActionPreference = 'Stop'

$work = '${PTP_INPUT_7D3EF84E88}'
$layout = Join-Path $work 'layout_v107'
$previewRoot = Join-Path $layout 'preview'
$sourceScript = Join-Path $work 'render_sullyland_font_color_preview.ps1'
$generatedScript = Join-Path $layout 'render_sullyland_v107_font_preview.ps1'
New-Item -ItemType Directory -Path $previewRoot -Force | Out-Null

$text = [IO.File]::ReadAllText($sourceScript, [Text.Encoding]::UTF8)
$replacements = @(
    [pscustomobject]@{ Needle = '$work = ''${PTP_INPUT_7D3EF84E88}'''; Replacement = ('$work = ''${PTP_INPUT_7D3EF84E88}''' + [Environment]::NewLine + '$previewRoot = ''${PTP_INPUT_199972D48C}''') }
    [pscustomobject]@{ Needle = 'Size=35; Baseline=40'; Replacement = 'Size=36.75; Baseline=40' }
    [pscustomobject]@{ Needle = 'Size=35.6; Baseline=40'; Replacement = 'Size=37.38; Baseline=40' }
    [pscustomobject]@{ Needle = 'Size=26.5; Baseline=30'; Replacement = 'Size=27.825; Baseline=30' }
    [pscustomobject]@{ Needle = '同列为同一汉字。候选行：思源黑体3px描边、寒蝉全圆体2.5px描边；系统字库整字加粗1px并加1.5px描边（原系统FFU仅有覆盖图）。'; Replacement = '候选字形按已确认图二方案放大至原尺寸1.05倍；描边、字重增厚和字格位置保持图二参数。' }
    [pscustomobject]@{ Needle = '"拟用：$($spec.Candidate)（全字加粗1px，描边${strokeText}px）"'; Replacement = '"拟用：$($spec.Candidate)（字形1.05×，全字加粗1px，描边${strokeText}px）"' }
    [pscustomobject]@{ Needle = '"拟用：$($spec.Candidate)（描边${strokeText}px）"'; Replacement = '"拟用：$($spec.Candidate)（字形1.05×，描边${strokeText}px）"' }
    [pscustomobject]@{ Needle = '$path = Join-Path $work ("Sullyland_10glyph_" + $style.Id + "_outline_preview.png")'; Replacement = '$path = Join-Path $previewRoot ("Sullyland_10glyph_" + $style.Id + "_outline_preview.png")' }
    [pscustomobject]@{ Needle = '$rawPath = Join-Path $work ("font_masks_" + [IO.Path]::GetFileNameWithoutExtension($spec.File) + ".raw")'; Replacement = '$rawPath = Join-Path $previewRoot ("font_masks_" + [IO.Path]::GetFileNameWithoutExtension($spec.File) + ".raw")' }
    [pscustomobject]@{ Needle = '$buildManifestPath = Join-Path $work ''font_build_masks.json'''; Replacement = '$buildManifestPath = Join-Path $previewRoot ''font_build_masks.json''' }
    [pscustomobject]@{ Needle = '$manifestPath = Join-Path $work ''Sullyland_10glyph_font_style_preview.json'''; Replacement = '$manifestPath = Join-Path $previewRoot ''Sullyland_10glyph_font_style_preview.json''' }
    [pscustomobject]@{ Needle = 'enlargement = ''3x nearest-neighbor from FFU-size glyph cells'''; Replacement = 'enlargement = ''Candidate glyph raster size is 1.05x the confirmed figure-2 settings; native FFU cells and advance widths are unchanged.''' }
    [pscustomobject]@{ Needle = '$manifest.note = ''The two story FFUs store white fill, black outline and antialias colors directly; the black-fill/white-outline view inverts those exact nontransparent native pixels. Candidate advfont.ffu glyphs use a 3-native-pixel renderer outline and advfont2.ffu glyphs use a 2.5-native-pixel renderer outline. sysfont.ffu stores coverage only, so its two rows demonstrate the requested renderer colorways using a 1.5-pixel opposite-color edge; that edge is not separately encoded in sysfont.ffu. The sysfont candidate is additionally thickened across the whole glyph mask by a 1-native-pixel morphological expansion.'''; Replacement = '$manifest.note = ''This preview uses the agreed figure-2 families and the same two color presentations. Candidate raster sizes are 1.05x the accepted settings; FFU cell advance, baseline, stroke widths, whole-glyph thickening and in-cell shifts are otherwise unchanged. This is a preview and does not modify a patch.''' }
)

foreach ($item in $replacements) {
    $needle = $item.Needle
    if (-not $text.Contains($needle)) {
        throw "Expected preview source text not found: $needle"
    }
    $text = $text.Replace($needle, $item.Replacement)
}

[IO.File]::WriteAllText($generatedScript, $text, [Text.UTF8Encoding]::new($true))
& $generatedScript

$manifestPath = Join-Path $previewRoot 'Sullyland_10glyph_font_style_preview.json'
$manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
if ($manifest.styles.Count -ne 2 -or $manifest.font_files.Count -ne 3) {
    throw 'Preview must include two color styles and all three approved fonts.'
}
 $originalSizes = @{ 'advfont.ffu' = 35; 'advfont2.ffu' = 35.6; 'sysfont.ffu' = 26.5 }
foreach ($font in $manifest.font_files) {
    if ([Math]::Abs(([double]$font.candidate_raster_px / [double]$originalSizes[$font.source]) - 1.05) -gt 0.00001) {
        throw "Unexpected 1.05x raster size for $($font.source)."
    }
}
Write-Output ("Preview ready: {0}" -f $previewRoot)
