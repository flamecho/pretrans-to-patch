$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$work = '${PTP_INPUT_B67B416256}'
$fontDir = Join-Path $work 'unpacked\base_system\WINDOW\FONT'
$candidateDir = '${PTP_INPUT_41F8C2A51A}'
$chars = @('私','大','人','日','月','学','校','生','花','本')
$scale = 3
$columnWidth = 160
$leftMargin = 260
$groupTitleHeight = 30
$rowLabelHeight = 25
$groupGap = 24
$headerHeight = 82
$canvasWidth = $leftMargin + $columnWidth * $chars.Count + 20

$fontCollection = [System.Drawing.Text.PrivateFontCollection]::new()
$fontCollection.AddFontFile((Join-Path $candidateDir 'SourceHanSansSC-Regular.otf'))
$fontCollection.AddFontFile((Join-Path $candidateDir 'SourceHanSansSC-Medium.otf'))
$fontCollection.AddFontFile((Join-Path $candidateDir 'SourceHanSansSC-Light.otf'))
$chillDir = '${PTP_INPUT_46CD3CFB50}'
$heiDir = '${PTP_INPUT_E9F89380C5}'
$chillBoldPath = Join-Path $chillDir 'ChillRoundFBold.otf'
$hei300Path = Join-Path $heiDir 'LXGW975HeiSC-300W.ttf'
$fontCollection.AddFontFile($chillBoldPath)
$fontCollection.AddFontFile($hei300Path)
$regularFamily = $fontCollection.Families | Where-Object { $_.Name -eq '思源黑体' } | Select-Object -First 1
$chillBoldFamily = $fontCollection.Families | Where-Object { $_.Name -eq '寒蝉全圆体 Bold' } | Select-Object -First 1
$hei300Family = $fontCollection.Families | Where-Object { $_.Name -eq '霞鹜975黑体SC 300W' } | Select-Object -First 1
if (-not $regularFamily -or -not $chillBoldFamily -or -not $hei300Family) {
    throw 'Could not load all selected Chinese font faces.'
}

function Read-U32([byte[]]$data,[int]$offset) {
    return [BitConverter]::ToUInt32($data,$offset)
}

function Read-FFU([string]$path) {
    $data = [IO.File]::ReadAllBytes($path)
    if ($data[0] -ne 0x55 -or $data[1] -ne 0x46) { throw "Unexpected FFU signature: $path" }
    $rangeStart = [int](Read-U32 $data 20)
    $tableStart = [int](Read-U32 $data 24)
    $pixelsStart = [int](Read-U32 $data 28)
    $map = @{}
    for ($p = $rangeStart; $p -lt $tableStart; $p += 12) {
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
        TableStart = $tableStart
        PixelsStart = $pixelsStart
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
    $colors = [System.Drawing.Color[]]::new($width * $height)
    $coverage = [byte[]]::new($width * $height)
    $minX = $width; $minY = $height; $maxX = -1; $maxY = -1
    $visibleMinX = $width; $visibleMinY = $height; $visibleMaxX = -1; $visibleMaxY = -1
    $solid = 0
    for ($y = 0; $y -lt $height; $y++) {
        for ($x = 0; $x -lt $width; $x++) {
            $packed = $font.Data[$font.PixelsStart + $offset + $y * $stride + [int][Math]::Floor($x / 2)]
            if (($x % 2) -eq 0) { $paletteIndex = ($packed -shr 4) } else { $paletteIndex = ($packed -band 15) }
            $p = 4 * $paletteIndex
            $b = [int]$font.Palette[$p]
            $g = [int]$font.Palette[$p + 1]
            $r = [int]$font.Palette[$p + 2]
            $a = [int]$font.Palette[$p + 3]
            $pos = $y * $width + $x
            $colors[$pos] = [System.Drawing.Color]::FromArgb($a,$r,$g,$b)
            $value = [int][Math]::Round(([Math]::Max($b,[Math]::Max($g,$r)) * $a) / 255.0)
            $coverage[$pos] = [byte]$value
            if ($a -gt 0) {
                if ($x -lt $visibleMinX) { $visibleMinX = $x }
                if ($x -gt $visibleMaxX) { $visibleMaxX = $x }
                if ($y -lt $visibleMinY) { $visibleMinY = $y }
                if ($y -gt $visibleMaxY) { $visibleMaxY = $y }
            }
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
    return [pscustomobject]@{
        Width = $width
        Height = $height
        Colors = $colors
        Coverage = $coverage
        SolidPixels = $solid
        InkBounds = @($minX,$minY,($maxX + 1),($maxY + 1))
        VisibleBounds = if ($visibleMaxX -ge $visibleMinX) {
            @($visibleMinX,$visibleMinY,($visibleMaxX + 1),($visibleMaxY + 1))
        } else {
            @($minX,$minY,($maxX + 1),($maxY + 1))
        }
        Index = $index
        RecordSha256 = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($record)).ToLowerInvariant()
    }
}

function New-CandidateGlyph([string]$character,[object]$nativeGlyph,[object]$family,[single]$size,[single]$baseline,[single]$shiftX,[single]$shiftY,[single]$scaleX,[single]$scaleY,[single]$boldExpand) {
    $temp = [System.Drawing.Bitmap]::new(128,128,[System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $tg = [System.Drawing.Graphics]::FromImage($temp)
    $tg.Clear([System.Drawing.Color]::Transparent)
    $tg.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $tg.PageUnit = [System.Drawing.GraphicsUnit]::Pixel
    $tg.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $candidateFont = [System.Drawing.Font]::new($family,[single]$size,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
    $format = [System.Drawing.StringFormat]::GenericTypographic.Clone()
    $brush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::White)
    $emHeight = [double]$family.GetEmHeight([System.Drawing.FontStyle]::Regular)
    $cellAscent = [double]$family.GetCellAscent([System.Drawing.FontStyle]::Regular)
    $baselineOffset = $size * $cellAscent / $emHeight
    $originX = 20.0 + ($nativeGlyph.Width / 2.0)
    $originY = 20.0 + ($nativeGlyph.Height / 2.0)
    $matrix = [System.Drawing.Drawing2D.Matrix]::new(
        $scaleX,0.0,0.0,$scaleY,
        ($originX * (1.0 - $scaleX) + $shiftX),
        ($originY * (1.0 - $scaleY) + $shiftY)
    )
    $tg.Transform = $matrix
    $drawX = 20.0 + ($nativeGlyph.Width - $size) / 2.0
    $drawY = 20.0 + $baseline - $baselineOffset
    $tg.DrawString($character,$candidateFont,$brush,[single]$drawX,[single]$drawY,$format)
    $tg.ResetTransform()
    $coverage = [byte[]]::new($nativeGlyph.Width * $nativeGlyph.Height)
    $clipCount = 0
    $minX = $nativeGlyph.Width; $minY = $nativeGlyph.Height
    $maxX = -1; $maxY = -1
    for ($y = 0; $y -lt 128; $y++) {
        for ($x = 0; $x -lt 128; $x++) {
            $alpha = $temp.GetPixel($x,$y).A
            if ($alpha -eq 0) { continue }
            $tx = $x - 20; $ty = $y - 20
            if ($tx -lt 0 -or $tx -ge $nativeGlyph.Width -or $ty -lt 0 -or $ty -ge $nativeGlyph.Height) {
                $clipCount++
                continue
            }
            $coverage[$ty * $nativeGlyph.Width + $tx] = $alpha
            if ($alpha -ge 128) {
                if ($tx -lt $minX) { $minX = $tx }
                if ($tx -gt $maxX) { $maxX = $tx }
                if ($ty -lt $minY) { $minY = $ty }
                if ($ty -gt $maxY) { $maxY = $ty }
            }
        }
    }
    $matrix.Dispose(); $candidateFont.Dispose(); $format.Dispose(); $brush.Dispose(); $tg.Dispose(); $temp.Dispose()
    if ($boldExpand -gt 0) {
        $expanded = [byte[]]::new($coverage.Length)
        $radius = [int][Math]::Ceiling($boldExpand)
        for ($y = 0; $y -lt $nativeGlyph.Height; $y++) {
            for ($x = 0; $x -lt $nativeGlyph.Width; $x++) {
                $maxAlpha = 0
                for ($dy = -$radius; $dy -le $radius; $dy++) {
                    $ny = $y + $dy
                    if ($ny -lt 0 -or $ny -ge $nativeGlyph.Height) { continue }
                    for ($dx = -$radius; $dx -le $radius; $dx++) {
                        if (($dx * $dx + $dy * $dy) -gt ($boldExpand * $boldExpand)) { continue }
                        $nx = $x + $dx
                        if ($nx -lt 0 -or $nx -ge $nativeGlyph.Width) { continue }
                        $value = [int]$coverage[$ny * $nativeGlyph.Width + $nx]
                        if ($value -gt $maxAlpha) { $maxAlpha = $value }
                    }
                }
                $expanded[$y * $nativeGlyph.Width + $x] = [byte]$maxAlpha
            }
        }
        $coverage = $expanded
        $minX = $nativeGlyph.Width; $minY = $nativeGlyph.Height
        $maxX = -1; $maxY = -1
        for ($y = 0; $y -lt $nativeGlyph.Height; $y++) {
            for ($x = 0; $x -lt $nativeGlyph.Width; $x++) {
                if ($coverage[$y * $nativeGlyph.Width + $x] -lt 128) { continue }
                if ($x -lt $minX) { $minX = $x }
                if ($x -gt $maxX) { $maxX = $x }
                if ($y -lt $minY) { $minY = $y }
                if ($y -gt $maxY) { $maxY = $y }
            }
        }
    }
    return [pscustomobject]@{
        Width = $nativeGlyph.Width
        Height = $nativeGlyph.Height
        Coverage = $coverage
        ClipCount = $clipCount
        RasterFontSize = $size
        BoldExpandNativePx = $boldExpand
        InkBounds = @($minX,$minY,($maxX + 1),($maxY + 1))
        RasterSha256 = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($coverage)).ToLowerInvariant()
    }
}

function New-StyledMaskBitmap([int]$width,[int]$height,[byte[]]$mask,[System.Drawing.Color]$fillColor,[System.Drawing.Color]$outlineColor,[double]$strokeRadius) {
    $dilated = [byte[]]::new($mask.Length)
    $radius = [int][Math]::Ceiling($strokeRadius)
    for ($y = 0; $y -lt $height; $y++) {
        for ($x = 0; $x -lt $width; $x++) {
            $maxAlpha = 0
            for ($dy = -$radius; $dy -le $radius; $dy++) {
                $ny = $y + $dy
                if ($ny -lt 0 -or $ny -ge $height) { continue }
                for ($dx = -$radius; $dx -le $radius; $dx++) {
                    if (($dx * $dx + $dy * $dy) -gt ($strokeRadius * $strokeRadius)) { continue }
                    $nx = $x + $dx
                    if ($nx -lt 0 -or $nx -ge $width) { continue }
                    $v = [int]$mask[$ny * $width + $nx]
                    if ($v -gt $maxAlpha) { $maxAlpha = $v }
                }
            }
            $dilated[$y * $width + $x] = [byte]$maxAlpha
        }
    }
    $bitmap = [System.Drawing.Bitmap]::new($width,$height,[System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    for ($i = 0; $i -lt $mask.Length; $i++) {
        $fillAlpha = [int]$mask[$i]
        $outerAlpha = [Math]::Max(0,([int]$dilated[$i] - $fillAlpha))
        $outAlpha = $fillAlpha + [int][Math]::Round($outerAlpha * (1.0 - $fillAlpha / 255.0))
        if ($outAlpha -le 0) { continue }
        $r = [int][Math]::Round(($fillColor.R * $fillAlpha + $outlineColor.R * $outerAlpha * (1.0 - $fillAlpha / 255.0)) / $outAlpha)
        $g = [int][Math]::Round(($fillColor.G * $fillAlpha + $outlineColor.G * $outerAlpha * (1.0 - $fillAlpha / 255.0)) / $outAlpha)
        $b = [int][Math]::Round(($fillColor.B * $fillAlpha + $outlineColor.B * $outerAlpha * (1.0 - $fillAlpha / 255.0)) / $outAlpha)
        $bitmap.SetPixel($i % $width,[int][Math]::Floor($i / $width),[System.Drawing.Color]::FromArgb($outAlpha,$r,$g,$b))
    }
    return $bitmap
}

function New-SourceBitmap([object]$glyph,[string]$style,[bool]$hasNativeColors,[double]$strokeRadius) {
    if ($hasNativeColors) {
        $bitmap = [System.Drawing.Bitmap]::new($glyph.Width,$glyph.Height,[System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
        for ($i = 0; $i -lt $glyph.Colors.Length; $i++) {
            $c = $glyph.Colors[$i]
            if ($c.A -eq 0) { continue }
            if ($style -eq 'black-white') {
                $c = [System.Drawing.Color]::FromArgb($c.A,(255 - $c.R),(255 - $c.G),(255 - $c.B))
            }
            $bitmap.SetPixel($i % $glyph.Width,[int][Math]::Floor($i / $glyph.Width),$c)
        }
        return $bitmap
    }
    $fill = if ($style -eq 'black-white') { [System.Drawing.Color]::Black } else { [System.Drawing.Color]::White }
    $outline = if ($style -eq 'black-white') { [System.Drawing.Color]::White } else { [System.Drawing.Color]::Black }
    return New-StyledMaskBitmap $glyph.Width $glyph.Height $glyph.Coverage $fill $outline $strokeRadius
}

function Draw-Cell([System.Drawing.Graphics]$graphics,[System.Drawing.Bitmap]$bitmap,[int]$x,[int]$y,[int]$cellWidth,[int]$cellHeight) {
    $displayWidth = $bitmap.Width * $scale
    $displayHeight = $bitmap.Height * $scale
    $drawX = $x + [int](($cellWidth * $scale - $displayWidth) / 2)
    $drawY = $y + [int](($cellHeight * $scale - $displayHeight) / 2)
    $destination = [System.Drawing.Rectangle]::new($drawX,$drawY,$displayWidth,$displayHeight)
    $graphics.DrawImage($bitmap,$destination,0,0,$bitmap.Width,$bitmap.Height,[System.Drawing.GraphicsUnit]::Pixel)
}

$fileSpecs = @(
    [pscustomobject]@{ File='advfont.ffu'; Label='advfont.ffu — 剧情常规字库'; Candidate='思源黑体 CN Regular'; Family=$regularFamily; Size=35; Baseline=40; ShiftX=-0.75; ShiftY=-3.05; ScaleX=1.0; ScaleY=1.0; Stroke=3.0; BoldExpand=0.0; CellW=48; CellH=48; NativeColors=$true },
    [pscustomobject]@{ File='advfont2.ffu'; Label='advfont2.ffu — 剧情偏重字库'; Candidate='寒蝉全圆体 Bold'; Family=$chillBoldFamily; Size=35.6; Baseline=40; ShiftX=-0.15; ShiftY=-3.15; ScaleX=1.0; ScaleY=1.0; Stroke=2.5; BoldExpand=0.0; CellW=48; CellH=48; NativeColors=$true },
    [pscustomobject]@{ File='sysfont.ffu'; Label='sysfont.ffu — 系统界面小字库'; Candidate='霞鹜975黑体 SC 300W'; Family=$hei300Family; Size=26.5; Baseline=30; ShiftX=0.3; ShiftY=-3.0; ScaleX=1.024; ScaleY=0.94; Stroke=1.5; BoldExpand=1.0; CellW=30; CellH=33; NativeColors=$false }
)
$fonts = @{}
foreach ($spec in $fileSpecs) { $fonts[$spec.File] = Read-FFU (Join-Path $fontDir $spec.File) }

$styles = @(
    [pscustomobject]@{ Id='black-white'; Title='黑字白边  |  BLACK TEXT + WHITE OUTLINE'; Fill=[System.Drawing.Color]::Black; Outline=[System.Drawing.Color]::White },
    [pscustomobject]@{ Id='white-black'; Title='白字黑边  |  WHITE TEXT + BLACK OUTLINE'; Fill=[System.Drawing.Color]::White; Outline=[System.Drawing.Color]::Black }
)
$manifest = [ordered]@{
    game = '[NS-JP]Sullyland Nursery Rhyme'
    preview_only = $true
    patch_modified = $false
    runtime_tested = $false
    sample_characters = $chars -join ''
    enlargement = '3x nearest-neighbor from FFU-size glyph cells'
    styles = @()
    font_files = @()
}

foreach ($spec in $fileSpecs) {
    $candidatePath = if ($spec.File -eq 'advfont2.ffu') { $chillBoldPath } elseif ($spec.File -eq 'sysfont.ffu') { $hei300Path } else { Join-Path $candidateDir 'SourceHanSansSC-Regular.otf' }
    $manifest.font_files += [pscustomobject]@{
        source = $spec.File
        source_sha256 = $fonts[$spec.File].Hash
        source_native_appearance = if ($spec.NativeColors) { 'opaque white glyph with black outline and palette antialiasing' } else { 'grayscale/alpha coverage mask; no separate outline pixels' }
        candidate = $spec.Candidate
        candidate_path = $candidatePath
        candidate_sha256 = (Get-FileHash -LiteralPath $candidatePath -Algorithm SHA256).Hash.ToLowerInvariant()
        cell = "$($spec.CellW)x$($spec.CellH)"
        candidate_raster_px = $spec.Size
        candidate_bold_expansion_native_px = $spec.BoldExpand
        preview_outline_width_native_px = $spec.Stroke
        cell_shift_x_px = $spec.ShiftX
        cell_shift_y_px = $spec.ShiftY
        glyph_scale_x = $spec.ScaleX
        glyph_scale_y = $spec.ScaleY
    }
}

foreach ($style in $styles) {
    $groupRowHeight = $rowLabelHeight + 48 * $scale + 12
    $canvasHeight = $headerHeight + 3 * ($groupTitleHeight + 2 * $groupRowHeight) + 2 * $groupGap + 16
    $sheet = [System.Drawing.Bitmap]::new($canvasWidth,$canvasHeight,[System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $graphics = [System.Drawing.Graphics]::FromImage($sheet)
    $graphics.Clear([System.Drawing.Color]::FromArgb(255,242,242,242))
    $graphics.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::NearestNeighbor
    $graphics.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::Half
    $titleFont = [System.Drawing.Font]::new($regularFamily,19,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
    $labelFont = [System.Drawing.Font]::new($regularFamily,14,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
    $smallFont = [System.Drawing.Font]::new($regularFamily,11,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
    $charFont = [System.Drawing.Font]::new($regularFamily,22,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
    $black = [System.Drawing.Brushes]::Black
    $graphics.DrawString('Sullyland Nursery Rhyme — 十字形原版/候选字形对照',$titleFont,$black,8,4)
    $graphics.DrawString($style.Title,$labelFont,$black,8,29)
    $graphics.DrawString('同列为同一汉字。候选行：思源黑体3px描边、寒蝉全圆体2.5px描边；系统字库整字加粗1px并加1.5px描边（原系统FFU仅有覆盖图）。',$smallFont,$black,8,49)
    for ($i = 0; $i -lt $chars.Count; $i++) {
        $measure = $graphics.MeasureString($chars[$i],$charFont)
        $charX = $leftMargin + $i * $columnWidth + [int](($columnWidth - $measure.Width) / 2)
        $graphics.DrawString($chars[$i],$charFont,$black,$charX,$headerHeight - 16)
    }

    $groupRecords = @()
    $y = $headerHeight
    foreach ($spec in $fileSpecs) {
        $source = $fonts[$spec.File]
        $graphics.DrawString($spec.Label,$labelFont,$black,8,$y + 4)
        $y += $groupTitleHeight
        $originalGlyphs = @()
        $candidateGlyphs = @()
        $sampleRecords = @()
        $outlineExtent = [int][Math]::Floor($spec.Stroke)
        foreach ($character in $chars) {
            $original = Get-Glyph $source $character
            $candidate = New-CandidateGlyph $character $original $spec.Family $spec.Size $spec.Baseline $spec.ShiftX $spec.ShiftY $spec.ScaleX $spec.ScaleY $spec.BoldExpand
            $originalGlyphs += $original
            $candidateGlyphs += $candidate
            $sampleRecords += [pscustomobject]@{
                character = $character
                glyph_index = $original.Index
                native_cell = "$($original.Width)x$($original.Height)"
                native_ink_bounds = $original.InkBounds
                native_visual_bounds = $original.VisibleBounds
                native_record_sha256 = $original.RecordSha256
                candidate_raster_px = $candidate.RasterFontSize
                candidate_bold_expansion_native_px = $candidate.BoldExpandNativePx
                candidate_ink_bounds_before_outline = $candidate.InkBounds
                candidate_ink_bounds_after_outline = @(
                    [Math]::Max(0,$candidate.InkBounds[0] - $outlineExtent),
                    [Math]::Max(0,$candidate.InkBounds[1] - $outlineExtent),
                    [Math]::Min($candidate.Width,$candidate.InkBounds[2] + $outlineExtent),
                    [Math]::Min($candidate.Height,$candidate.InkBounds[3] + $outlineExtent)
                )
                candidate_clipped_pixels = $candidate.ClipCount
                candidate_mask_sha256 = $candidate.RasterSha256
            }
        }
        $strokeText = '{0:0.#}' -f $spec.Stroke
        $candidateLabel = if ($spec.BoldExpand -gt 0) {
            "拟用：$($spec.Candidate)（全字加粗1px，描边${strokeText}px）"
        } else {
            "拟用：$($spec.Candidate)（描边${strokeText}px）"
        }
        foreach ($row in @(
            [pscustomobject]@{ Label='原版游戏 FFU 字形'; Glyphs=$originalGlyphs; IsSource=$true },
            [pscustomobject]@{ Label=$candidateLabel; Glyphs=$candidateGlyphs; IsSource=$false }
        )) {
            $graphics.DrawString($row.Label,$smallFont,$black,8,$y + 8)
            for ($i = 0; $i -lt $chars.Count; $i++) {
                $cellW = $row.Glyphs[$i].Width
                $cellH = $row.Glyphs[$i].Height
                $slotHeight = 48
                $gx = $leftMargin + $i * $columnWidth + [int](($columnWidth - $cellW * $scale) / 2)
                $gy = $y + $rowLabelHeight + [int](($slotHeight - $cellH) * $scale / 2)
                $box = [System.Drawing.Rectangle]::new($gx,$gy,$cellW * $scale,$cellH * $scale)
                $cellBrush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(255,116,116,116))
                $graphics.FillRectangle($cellBrush,$box)
                $cellBrush.Dispose()
                if ($row.IsSource) {
                    $bmp = New-SourceBitmap $row.Glyphs[$i] $style.Id $spec.NativeColors 1.0
                } else {
                    $stroke = if ($row.IsSource) { 1.0 } else { $spec.Stroke }
                    $bmp = New-StyledMaskBitmap $cellW $cellH $row.Glyphs[$i].Coverage $style.Fill $style.Outline $stroke
                }
                Draw-Cell $graphics $bmp $gx $gy $cellW $cellH
                $bmp.Dispose()
                $pen = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(255,185,185,185),1)
                $graphics.DrawRectangle($pen,$box)
                $pen.Dispose()
            }
            $y += $rowLabelHeight + 48 * $scale + 12
        }
        $groupRecords += [pscustomobject]@{
            source = $spec.File
            candidate = $spec.Candidate
            raster_size_px = $spec.Size
            candidate_bold_expansion_native_px = $spec.BoldExpand
            shared_baseline_y = $spec.Baseline
            cell_shift_x_px = $spec.ShiftX
            cell_shift_y_px = $spec.ShiftY
            glyph_scale_x = $spec.ScaleX
            glyph_scale_y = $spec.ScaleY
            outline_width_native_px = $spec.Stroke
            samples = $sampleRecords
        }
        $y += $groupGap
    }

    $path = Join-Path $work ("Sullyland_10glyph_" + $style.Id + "_outline_preview.png")
    $sheet.Save($path,[System.Drawing.Imaging.ImageFormat]::Png)
    $manifest.styles += [pscustomobject]@{
        id = $style.Id
        title = $style.Title
        fill = "#{0:X2}{1:X2}{2:X2}" -f $style.Fill.R,$style.Fill.G,$style.Fill.B
        outline = "#{0:X2}{1:X2}{2:X2}" -f $style.Outline.R,$style.Outline.G,$style.Outline.B
        source_stroke_width_native_pixels = 1.0
        output = $path
        font_groups = $groupRecords
    }
    $graphics.Dispose(); $sheet.Dispose()
    $titleFont.Dispose(); $labelFont.Dispose(); $smallFont.Dispose(); $charFont.Dispose()
    Write-Output $path
}

# Keep the approved GDI raster settings for the full Han-character bake.
# The previews remain the acceptance record; these raw masks are temporary
# build inputs consumed by build_sullyland_fonts.py.
$coveragePath = Join-Path $work 'font_coverage_audit.json'
if (-not (Test-Path -LiteralPath $coveragePath)) {
    throw "Missing font coverage audit: $coveragePath"
}
$coverageAudit = Get-Content -LiteralPath $coveragePath -Raw -Encoding UTF8 | ConvertFrom-Json
$hanCharacters = @(
    $coverageAudit.required_characters |
        Where-Object {
            $codepoint = [int][char]$_.character
            ($codepoint -ge 0x3400 -and $codepoint -le 0x4DBF) -or
            ($codepoint -ge 0x4E00 -and $codepoint -le 0x9FFF) -or
            ($codepoint -ge 0xF900 -and $codepoint -le 0xFAFF)
        } |
        ForEach-Object { [string]$_.character } |
        Sort-Object -Unique
)
if ($hanCharacters.Count -eq 0) { throw 'No visible Han characters found for font build.' }

$buildFontDir = Join-Path $work 'unpacked\base_system\WINDOW\FONT'
$buildFonts = @{}
foreach ($spec in $fileSpecs) {
    $buildFonts[$spec.File] = Read-FFU (Join-Path $buildFontDir $spec.File)
}
$buildManifest = [ordered]@{
    game = '[NS-JP]Sullyland Nursery Rhyme'
    source_fonts = @()
    records = @()
    required_han_characters = $hanCharacters.Count
    note = 'Temporary raw masks use the same approved System.Drawing GDI raster, font size, baseline, offsets, scaling, and whole-glyph bold expansion as the accepted preview.'
}
$rawFiles = @{}
foreach ($spec in $fileSpecs) {
    $rawPath = Join-Path $work ("font_masks_" + [IO.Path]::GetFileNameWithoutExtension($spec.File) + ".raw")
    $rawStream = [IO.File]::Open($rawPath,[IO.FileMode]::Create,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try {
        $records = @()
        foreach ($character in $hanCharacters) {
            $key = Get-CharacterKey $character
            if ($buildFonts[$spec.File].Map.ContainsKey($key)) {
                $nativeGlyph = Get-Glyph $buildFonts[$spec.File] $character
            } else {
                $cellWidth = if ($spec.File -eq 'sysfont.ffu') { 30 } else { 48 }
                $cellHeight = if ($spec.File -eq 'sysfont.ffu') { 33 } else { 48 }
                $nativeGlyph = [pscustomobject]@{ Width=$cellWidth; Height=$cellHeight }
            }
            $candidate = New-CandidateGlyph $character $nativeGlyph $spec.Family $spec.Size $spec.Baseline $spec.ShiftX $spec.ShiftY $spec.ScaleX $spec.ScaleY $spec.BoldExpand
            if ($candidate.ClipCount -gt 0) {
                throw ("Candidate Han glyph {0} clipped in {1}: {2} pixels" -f $character,$spec.File,$candidate.ClipCount)
            }
            $offset = $rawStream.Position
            $rawStream.Write($candidate.Coverage,0,$candidate.Coverage.Length)
            $records += [pscustomobject]@{
                character = $character
                codepoint = [int][char]$character
                width = $candidate.Width
                height = $candidate.Height
                offset = $offset
                length = $candidate.Coverage.Length
                coverage_sha256 = $candidate.RasterSha256
            }
        }
        $buildManifest.source_fonts += [pscustomobject]@{
            file = $spec.File
            sha256 = $buildFonts[$spec.File].Hash
            candidate = $spec.Candidate
            raster_size_px = $spec.Size
            baseline_y = $spec.Baseline
            cell_shift_x_px = $spec.ShiftX
            cell_shift_y_px = $spec.ShiftY
            glyph_scale_x = $spec.ScaleX
            glyph_scale_y = $spec.ScaleY
            bold_expansion_native_px = $spec.BoldExpand
            outline_width_native_px = $spec.Stroke
            baked_outline = $spec.NativeColors
        }
        $buildManifest.records += [pscustomobject]@{
            font = $spec.File
            masks = $records
        }
        $rawFiles[$spec.File] = $rawPath
    }
    finally {
        $rawStream.Dispose()
    }
    Write-Output ("Baked {0} Han masks for {1}" -f $hanCharacters.Count,$spec.File)
}
$buildManifest.raw_files = $rawFiles
$buildManifestPath = Join-Path $work 'font_build_masks.json'
Set-Content -LiteralPath $buildManifestPath -Value ($buildManifest | ConvertTo-Json -Depth 8) -Encoding UTF8

$manifest.note = 'The two story FFUs store white fill, black outline and antialias colors directly; the black-fill/white-outline view inverts those exact nontransparent native pixels. Candidate advfont.ffu glyphs use a 3-native-pixel renderer outline and advfont2.ffu glyphs use a 2.5-native-pixel renderer outline. sysfont.ffu stores coverage only, so its two rows demonstrate the requested renderer colorways using a 1.5-pixel opposite-color edge; that edge is not separately encoded in sysfont.ffu. The sysfont candidate is additionally thickened across the whole glyph mask by a 1-native-pixel morphological expansion.'
$manifest.candidate_sources = @(
    [pscustomobject]@{
        font = '寒蝉全圆体 Bold'
        release = 'v3.200'
        source = 'https://github.com/Warren2060/ChillRound/releases/tag/v3.200'
        license = 'SIL Open Font License 1.1; reserved font name ChillRoundF/ChillRoundM'
        license_file = (Join-Path $chillDir 'LICENSE.txt')
    },
    [pscustomobject]@{
        font = '霞鹜975黑体 SC 300W'
        release = '26.06.20'
        source = 'https://github.com/lxgw/975Hei/releases/tag/26.06.20'
        license = 'SIL Open Font License 1.1'
        license_file = (Join-Path $heiDir 'OFL.txt')
    },
    [pscustomobject]@{
        font = '思源黑体 CN Regular'
        release = '2.005R'
        source = 'https://github.com/adobe-fonts/source-han-sans'
        license = 'SIL Open Font License 1.1'
        license_file = (Join-Path $candidateDir 'LICENSE.txt')
    }
)
$manifestPath = Join-Path $work 'Sullyland_10glyph_font_style_preview.json'
Set-Content -LiteralPath $manifestPath -Value ($manifest | ConvertTo-Json -Depth 10) -Encoding UTF8
$fontCollection.Dispose()
Write-Output $manifestPath
