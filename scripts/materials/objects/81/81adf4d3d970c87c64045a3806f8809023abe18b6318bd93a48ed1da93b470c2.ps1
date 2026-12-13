$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$work = '${PTP_INPUT_F1505D1459}'
$fontDir = '${PTP_INPUT_2BB5F54543}'
$candidateDir = '${PTP_INPUT_93CD6B5515}'
$chars = @('私','大','人','日','月','学','校','生','花','本')
$scale = 2
$columnWidth = 112
$leftMargin = 255
$titleHeight = 28
$rowLabelHeight = 23
$glyphCellSize = 48
$scaledCellSize = $glyphCellSize * $scale
$rowHeight = $rowLabelHeight + $scaledCellSize + 12
$groupGap = 20
$headerHeight = 54
$canvasWidth = $leftMargin + $columnWidth * $chars.Count + 16
$canvasHeight = $headerHeight + ($rowHeight * 6) + ($titleHeight * 3) + ($groupGap * 2) + 18
$sheet = [System.Drawing.Bitmap]::new($canvasWidth,$canvasHeight,[System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$graphics = [System.Drawing.Graphics]::FromImage($sheet)
$graphics.Clear([System.Drawing.Color]::FromArgb(255,242,242,242))
$graphics.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
$graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::NearestNeighbor
$graphics.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::Half

$fontCollection = [System.Drawing.Text.PrivateFontCollection]::new()
$fontCollection.AddFontFile((Join-Path $candidateDir 'SourceHanSansSC-Regular.otf'))
$fontCollection.AddFontFile((Join-Path $candidateDir 'SourceHanSansSC-Medium.otf'))
$fontCollection.AddFontFile((Join-Path $candidateDir 'SourceHanSansSC-Light.otf'))
$regularFamily = $fontCollection.Families | Where-Object { $_.Name -eq '思源黑体' } | Select-Object -First 1
$mediumFamily = $fontCollection.Families | Where-Object { $_.Name -eq '思源黑体 Medium' } | Select-Object -First 1
$lightFamily = $fontCollection.Families | Where-Object { $_.Name -eq '思源黑体 Light' } | Select-Object -First 1
if (-not $regularFamily -or -not $mediumFamily -or -not $lightFamily) { throw 'Could not load all Source Han Sans SC font faces.' }

$labelFont = [System.Drawing.Font]::new($regularFamily,14,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
$smallFont = [System.Drawing.Font]::new($regularFamily,11,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
$headerGlyphFont = [System.Drawing.Font]::new($regularFamily,20,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
$labelBrush = [System.Drawing.Brushes]::Black
$backgroundBrush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(255,228,228,228))
$borderPen = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(255,205,205,205),1)

function Read-U32([byte[]]$data,[int]$offset) {
    return [BitConverter]::ToUInt32($data,$offset)
}

function Read-FFU([string]$path) {
    $data = [IO.File]::ReadAllBytes($path)
    if ($data[0] -ne 0x55 -or $data[1] -ne 0x46) { throw "Unexpected FFU signature: $path" }
    $rangeStart = Read-U32 $data 20
    $tableStart = Read-U32 $data 24
    $pixelsStart = Read-U32 $data 28
    $map = @{}
    for ($p = [int]$rangeStart; $p -lt [int]$tableStart; $p += 12) {
        $start = Read-U32 $data $p
        $stop = Read-U32 $data ($p + 4)
        $first = Read-U32 $data ($p + 8)
        for ($code = $start; $code -lt $stop; $code++) {
            $map[[uint32]$code] = [int]($first + $code - $start)
        }
    }
    $palette = [byte[]]::new(64)
    [Array]::Copy($data,40,$palette,0,64)
    return [pscustomobject]@{
        Path = $path
        Data = $data
        TableStart = [int]$tableStart
        PixelsStart = [int]$pixelsStart
        Map = $map
        Palette = $palette
        Hash = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
    }
}

function Get-CharacterKey([string]$character) {
    $utf8 = [Text.Encoding]::UTF8.GetBytes($character)
    return [Convert]::ToUInt32([Convert]::ToHexString($utf8),16)
}

function Get-Glyph([object]$font,[string]$character) {
    $key = Get-CharacterKey $character
    if (-not $font.Map.ContainsKey($key)) { throw "Character $character is absent from $($font.Path)" }
    $index = [int]$font.Map[$key]
    $entry = $font.TableStart + 8 * $index
    $width = [int]$font.Data[$entry]
    $height = [int]$font.Data[$entry + 1]
    $length = [BitConverter]::ToUInt16($font.Data,$entry + 2)
    $offset = [int](Read-U32 $font.Data ($entry + 4))
    $stride = [int]([Math]::Ceiling($width / 8.0) * 4)
    $coverage = [byte[]]::new($width * $height)
    $minX = $width; $minY = $height; $maxX = -1; $maxY = -1
    $sum = 0; $solid = 0
    for ($y = 0; $y -lt $height; $y++) {
        for ($x = 0; $x -lt $width; $x++) {
            $packed = $font.Data[$font.PixelsStart + $offset + $y * $stride + [int][Math]::Floor($x / 2)]
            if (($x % 2) -eq 0) { $paletteIndex = ($packed -shr 4) } else { $paletteIndex = ($packed -band 15) }
            $p = 8 + 4 * $paletteIndex
            $b = [int]$font.Palette[$p]
            $g = [int]$font.Palette[$p + 1]
            $r = [int]$font.Palette[$p + 2]
            $a = [int]$font.Palette[$p + 3]
            $value = [int][Math]::Round(([Math]::Max($b,[Math]::Max($g,$r)) * $a) / 255.0)
            $coverage[$y * $width + $x] = [byte]$value
            $sum += $value
            if ($value -ge 128) {
                $solid++
                if ($x -lt $minX) { $minX = $x }
                if ($x -gt $maxX) { $maxX = $x }
                if ($y -lt $minY) { $minY = $y }
                if ($y -gt $maxY) { $maxY = $y }
            }
        }
    }
    if ($maxX -lt $minX) { throw "No visible pixels for $character in $($font.Path)" }
    $record = [byte[]]::new(8 + $length)
    [Array]::Copy($font.Data,$entry,$record,0,8)
    [Array]::Copy($font.Data,$font.PixelsStart + $offset,$record,8,$length)
    $recordHash = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($record)).ToLowerInvariant()
    return [pscustomobject]@{
        Index = $index
        Width = $width
        Height = $height
        Coverage = $coverage
        MinX = $minX
        MinY = $minY
        MaxX = $maxX
        MaxY = $maxY
        SolidPixels = $solid
        CoverageSum = $sum
        RecordSha256 = $recordHash
    }
}

function New-CandidateGlyph([string]$character,[object]$nativeGlyph,[object]$family,[int]$size,[int]$baseline) {
    $temp = [System.Drawing.Bitmap]::new(128,128,[System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $tg = [System.Drawing.Graphics]::FromImage($temp)
    $tg.Clear([System.Drawing.Color]::Transparent)
    $tg.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $tg.PageUnit = [System.Drawing.GraphicsUnit]::Pixel
    $tg.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $candidateFont = [System.Drawing.Font]::new($family,[single]$size,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
    $format = [System.Drawing.StringFormat]::GenericTypographic.Clone()
    $brush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::Black)
    $emHeight = [double]$family.GetEmHeight([System.Drawing.FontStyle]::Regular)
    $cellAscent = [double]$family.GetCellAscent([System.Drawing.FontStyle]::Regular)
    $baselineOffset = $size * $cellAscent / $emHeight
    $drawX = 20.0 + ($nativeGlyph.Width - $size) / 2.0
    $drawY = 20.0 + $baseline - $baselineOffset
    $tg.DrawString($character,$candidateFont,$brush,[single]$drawX,[single]$drawY,$format)
    $left = 128; $top = 128; $right = -1; $bottom = -1
    for ($y = 0; $y -lt 128; $y++) {
        for ($x = 0; $x -lt 128; $x++) {
            if ($temp.GetPixel($x,$y).A -gt 0) {
                if ($x -lt $left) { $left = $x }
                if ($x -gt $right) { $right = $x }
                if ($y -lt $top) { $top = $y }
                if ($y -gt $bottom) { $bottom = $y }
            }
        }
    }
    if ($right -lt $left) { throw "Candidate did not render $character using $($family.Name)" }
    $coverage = [byte[]]::new($nativeGlyph.Width * $nativeGlyph.Height)
    $targetMinX = $nativeGlyph.Width; $targetMinY = $nativeGlyph.Height
    $targetMaxX = -1; $targetMaxY = -1
    $clipCount = 0
    for ($y = $top; $y -le $bottom; $y++) {
        for ($x = $left; $x -le $right; $x++) {
            $alpha = $temp.GetPixel($x,$y).A
            if ($alpha -eq 0) { continue }
            $tx = $x - 20; $ty = $y - 20
            if ($tx -lt 0 -or $tx -ge $nativeGlyph.Width -or $ty -lt 0 -or $ty -ge $nativeGlyph.Height) {
                $clipCount++
                continue
            }
            $coverage[$ty * $nativeGlyph.Width + $tx] = $alpha
            if ($tx -lt $targetMinX) { $targetMinX = $tx }
            if ($tx -gt $targetMaxX) { $targetMaxX = $tx }
            if ($ty -lt $targetMinY) { $targetMinY = $ty }
            if ($ty -gt $targetMaxY) { $targetMaxY = $ty }
        }
    }
    $alphaBytes = [byte[]]::new($coverage.Length)
    [Array]::Copy($coverage,$alphaBytes,$coverage.Length)
    $hash = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($alphaBytes)).ToLowerInvariant()
    $candidateFont.Dispose(); $format.Dispose(); $brush.Dispose(); $tg.Dispose(); $temp.Dispose()
    return [pscustomobject]@{
        Width = $nativeGlyph.Width
        Height = $nativeGlyph.Height
        Coverage = $coverage
        MinX = $targetMinX
        MinY = $targetMinY
        MaxX = $targetMaxX
        MaxY = $targetMaxY
        ClipCount = $clipCount
        RasterFontSize = $size
        RasterSha256 = $hash
    }
}

function Draw-Glyph([object]$glyph,[int]$originX,[int]$originY) {
    $cell = [System.Drawing.Bitmap]::new($glyph.Width,$glyph.Height,[System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    for ($y = 0; $y -lt $glyph.Height; $y++) {
        for ($x = 0; $x -lt $glyph.Width; $x++) {
            $alpha = $glyph.Coverage[$y * $glyph.Width + $x]
            if ($alpha -gt 0) { $cell.SetPixel($x,$y,[System.Drawing.Color]::FromArgb([int]$alpha,0,0,0)) }
        }
    }
    $displayWidth = $glyph.Width * $scale
    $displayHeight = $glyph.Height * $scale
    $x = $originX + [int](($scaledCellSize - $displayWidth) / 2)
    $y = $originY + [int](($scaledCellSize - $displayHeight) / 2)
    $destination = [System.Drawing.Rectangle]::new($x,$y,$displayWidth,$displayHeight)
    $source = [System.Drawing.Rectangle]::new(0,0,$glyph.Width,$glyph.Height)
    $graphics.DrawImage($cell,$destination,0,0,$glyph.Width,$glyph.Height,[System.Drawing.GraphicsUnit]::Pixel)
    $graphics.DrawRectangle($borderPen,$x,$y,$displayWidth,$displayHeight)
    $cell.Dispose()
}

$fileSpecs = @(
    [pscustomobject]@{ File='advfont.ffu'; Label='advfont.ffu — 剧情常规字库（单格48×48）'; Candidate='思源黑体 CN Regular'; Family=$regularFamily; Size=40; Baseline=40 },
    [pscustomobject]@{ File='advfont2.ffu'; Label='advfont2.ffu — 剧情偏重字库（单格48×48）'; Candidate='思源黑体 CN Medium'; Family=$mediumFamily; Size=40; Baseline=40 },
    [pscustomobject]@{ File='sysfont.ffu'; Label='sysfont.ffu — 系统界面字库（单格30×33）'; Candidate='思源黑体 CN Light'; Family=$lightFamily; Size=28; Baseline=30 }
)

$titleFont = [System.Drawing.Font]::new($regularFamily,17,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
$graphics.DrawString('Sullyland Nursery Rhyme — 原版游戏字库与简体中文候选字形（十字对照）',$titleFont,$labelBrush,8,5)
$graphics.DrawString('每列为同一字符；原版字形直接取自游戏 FFU，按其原调色板还原；图片仅将原生字格最近邻放大 2 倍便于观察。',$smallFont,$labelBrush,8,29)
$columnX = $leftMargin
for ($i = 0; $i -lt $chars.Count; $i++) {
    $charFont = [System.Drawing.Font]::new($regularFamily,20,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
    $charSize = $graphics.MeasureString($chars[$i],$charFont)
    $labelX = $columnX + [int](($columnWidth - $charSize.Width) / 2)
    $graphics.DrawString($chars[$i],$charFont,$labelBrush,[single]$labelX,36)
    $charFont.Dispose()
    $columnX += $columnWidth
}

$manifest = [ordered]@{
    game = '[NS-JP]Sullyland Nursery Rhyme'
    preview_only = $true
    patch_modified = $false
    runtime_tested = $false
    sample_characters = $chars -join ''
    pixel_enlargement = '2x nearest-neighbor from native stored cell'
    decoding = 'FFU glyph map; actual 4-bit pixel values converted through each resource BGRA palette to grayscale coverage'
    outline = 'No added outline. Native FFU stores coverage masks; no separate outline field is present in the glyph records.'
    font_files = @()
    groups = @()
}

$fontGroups = @()
foreach ($spec in $fileSpecs) {
    $path = Join-Path $fontDir $spec.File
    $fontGroups += (Read-FFU $path)
    $candidateFile = if ($spec.Candidate -match 'Medium') { 'SourceHanSansSC-Medium.otf' } elseif ($spec.Candidate -match 'Light') { 'SourceHanSansSC-Light.otf' } else { 'SourceHanSansSC-Regular.otf' }
    $candidatePath = Join-Path $candidateDir $candidateFile
    $candidateHash = (Get-FileHash -LiteralPath $candidatePath -Algorithm SHA256).Hash.ToLowerInvariant()
    $manifest.font_files += [pscustomobject]@{
        source = $spec.File
        source_sha256 = $fontGroups[-1].Hash
        candidate = $spec.Candidate
        candidate_path = $candidatePath
        candidate_sha256 = $candidateHash
        cell = if ($spec.File -eq 'sysfont.ffu') { '30x33 for sample glyphs' } else { '48x48' }
        font_size_px = $spec.Size
    }
}

$y = $headerHeight
foreach ($groupIndex in 0..2) {
    $spec = $fileSpecs[$groupIndex]
    $font = $fontGroups[$groupIndex]
    $graphics.DrawString($spec.Label,$labelFont,$labelBrush,8,$y)
    $y += $titleHeight
    $glyphRecords = @()
    $originalGlyphs = @()
    $candidateGlyphs = @()
    foreach ($character in $chars) {
        $original = Get-Glyph $font $character
        $candidate = New-CandidateGlyph $character $original $spec.Family $spec.Size $spec.Baseline
        $originalGlyphs += $original
        $candidateGlyphs += $candidate
        $glyphRecords += [pscustomobject]@{
            character = $character
            glyph_index = $original.Index
            cell = "$($original.Width)x$($original.Height)"
            ink_bbox_coverage_ge_128 = @($original.MinX,$original.MinY,($original.MaxX + 1),($original.MaxY + 1))
            solid_coverage_pixels = $original.SolidPixels
            record_sha256 = $original.RecordSha256
            candidate_raster_size_px = $candidate.RasterFontSize
            candidate_ink_bbox = @($candidate.MinX,$candidate.MinY,($candidate.MaxX + 1),($candidate.MaxY + 1))
            candidate_clipped_pixels = $candidate.ClipCount
            candidate_mask_sha256 = $candidate.RasterSha256
        }
    }
    $graphics.DrawString('原版游戏 FFU',$smallFont,$labelBrush,8,$y + 8)
    for ($i = 0; $i -lt $chars.Count; $i++) {
        $x = $leftMargin + $i * $columnWidth + 8
        Draw-Glyph $originalGlyphs[$i] $x ($y + $rowLabelHeight)
    }
    $y += $rowHeight
    $graphics.DrawString("拟用 $($spec.Candidate)（$($spec.Size)px字形）",$smallFont,$labelBrush,8,$y + 8)
    for ($i = 0; $i -lt $chars.Count; $i++) {
        $x = $leftMargin + $i * $columnWidth + 8
        Draw-Glyph $candidateGlyphs[$i] $x ($y + $rowLabelHeight)
    }
    $manifest.groups += [pscustomobject]@{
        source = $spec.File
        source_sha256 = $font.Hash
        candidate = $spec.Candidate
        raster_size_px = $spec.Size
        shared_baseline_y = $spec.Baseline
        native_cell = if ($spec.File -eq 'sysfont.ffu') { '30x33 sample CJK glyphs' } else { '48x48' }
        samples = $glyphRecords
    }
    $y += $rowHeight + $groupGap
}

$previewPath = Join-Path $work 'Sullyland_10glyph_native_font_comparison.png'
$manifestPath = Join-Path $work 'Sullyland_10glyph_native_font_comparison.json'
$sheet.Save($previewPath,[System.Drawing.Imaging.ImageFormat]::Png)
$json = $manifest | ConvertTo-Json -Depth 8
Set-Content -LiteralPath $manifestPath -Value $json -Encoding UTF8
$graphics.Dispose(); $sheet.Dispose(); $fontCollection.Dispose()
Write-Output $previewPath
Write-Output $manifestPath
