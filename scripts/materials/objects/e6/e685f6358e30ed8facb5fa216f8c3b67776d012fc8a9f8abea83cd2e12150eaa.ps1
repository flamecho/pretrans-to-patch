$ErrorActionPreference = 'Stop'
$digitHelperSource = Get-Content -LiteralPath '${PTP_INPUT_D4AD4CBD37}' -Raw -Encoding UTF8
Add-Type -TypeDefinition $digitHelperSource -ReferencedAssemblies System.Drawing
[DigitFontNative]::CompressLzsFile('${PTP_INPUT_59298D21EF}','${PTP_INPUT_D9FB291DB4}')
[DigitFontNative]::DecompressLzsFile('${PTP_INPUT_D9FB291DB4}','${PTP_INPUT_4FC2B47EC6}')
Get-FileHash -LiteralPath '${PTP_INPUT_59298D21EF}','${PTP_INPUT_4FC2B47EC6}' -Algorithm SHA256
