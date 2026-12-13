$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$root='${PTP_INPUT_A0250A9EA5}'
$fontdir=Join-Path $root 'unpacked\base_system\WINDOW\FONT'
$chars=@('私','大','人','日','月','学','校','生','花','本')
$fontnames=@('advfont.ffu','advfont2.ffu','sysfont.ffu')
$cellW=116; $rowH=176; $labelH=26; $cellScale=2
$bmp=[System.Drawing.Bitmap]::new(($cellW*$chars.Count),($rowH*$fontnames.Count),[System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g=[System.Drawing.Graphics]::FromImage($bmp); $g.SmoothingMode=[System.Drawing.Drawing2D.SmoothingMode]::None; $g.InterpolationMode=[System.Drawing.Drawing2D.InterpolationMode]::NearestNeighbor
$font=New-Object System.Drawing.Font('Segoe UI',10,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
$gray=[System.Drawing.Color]::FromArgb(255,112,112,112); $white=[System.Drawing.Brushes]::White; $black=[System.Drawing.Brushes]::Black
function U32([byte[]]$b,[int]$o){ [BitConverter]::ToUInt32($b,$o) }
function GlyphIndex([byte[]]$b,[UInt32]$want){
 $r=U32 $b 20; $t=U32 $b 24
 for($p=$r;$p -lt $t;$p+=12){$s=U32 $b $p;$e=U32 $b ($p+4);$first=U32 $b ($p+8);if($want -ge $s -and $want -lt $e){return [int]($first+$want-$s)}}
 return -1
}
$y=0
foreach($name in $fontnames){
 $bytes=[IO.File]::ReadAllBytes((Join-Path $fontdir $name)); $ranges=U32 $bytes 20; $table=U32 $bytes 24; $pix=U32 $bytes 28
 $paletteStart=40; $rowStride=0
 $g.DrawString($name,$font,$white,4,$y+4)
 for($ci=0;$ci -lt $chars.Count;$ci++){
  $ch=$chars[$ci];$x=$ci*$cellW
  $g.FillRectangle((New-Object System.Drawing.SolidBrush($gray)),$x,$y+24,$cellW,$rowH-24)
  $g.DrawString($ch,$font,$white,$x+48,$y+2)
  $key=[Convert]::ToUInt32([Convert]::ToHexString([Text.Encoding]::UTF8.GetBytes($ch)),16)
  $idx=GlyphIndex $bytes $key
  if($idx -lt 0){$g.DrawString('MISS',$font,[System.Drawing.Brushes]::Red,$x+8,$y+80);continue}
  $eoff=$table+8*$idx;$w=$bytes[$eoff];$h=$bytes[$eoff+1];$len=[BitConverter]::ToUInt16($bytes,$eoff+2);$off=U32 $bytes ($eoff+4)
  $stride=[int]([Math]::Ceiling($w/8.0)*4);$gx=$x+[int](($cellW-$w*$cellScale)/2);$gy=$y+42+[int](($rowH-50-$h*$cellScale)/2)
  for($py=0;$py -lt $h;$py++){
   for($px=0;$px -lt $w;$px++){
    $by=$bytes[$pix+$off+$py*$stride+[int][Math]::Floor($px/2)];$pi=if(($px%2)-eq 0){($by -shr 4)}else{($by -band 15)}
    $pp=$paletteStart+4*$pi;$bgr=$bytes[$pp];$gg=$bytes[$pp+1];$rr=$bytes[$pp+2];$aa=$bytes[$pp+3]
    $c=[System.Drawing.Color]::FromArgb($aa,$rr,$gg,$bgr)
    $brush=New-Object System.Drawing.SolidBrush($c)
    $bmp.SetPixel($gx+$px*$cellScale,$gy+$py*$cellScale,$c);$bmp.SetPixel($gx+$px*$cellScale+1,$gy+$py*$cellScale,$c);$bmp.SetPixel($gx+$px*$cellScale,$gy+$py*$cellScale+1,$c);$bmp.SetPixel($gx+$px*$cellScale+1,$gy+$py*$cellScale+1,$c)
    $brush.Dispose()
   }
  }
 }
 $y+=$rowH
}
$out=Join-Path $root 'source_native_glyphs.png';$bmp.Save($out,[System.Drawing.Imaging.ImageFormat]::Png);$font.Dispose();$g.Dispose();$bmp.Dispose();Write-Output $out
