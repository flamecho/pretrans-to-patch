$ErrorActionPreference='Stop'
$source=Get-Content -LiteralPath '${PTP_INPUT_75D1ECB19A}' -Raw -Encoding UTF8
Add-Type -TypeDefinition $source -ReferencedAssemblies System.Drawing
[DigitFontNative]::DecompressLzsFile('${PTP_INPUT_21426A33D0}','${PTP_INPUT_63ABA21AF1}')
[DigitFontNative]::DecompressLzsFile('${PTP_INPUT_F577575EEC}','${PTP_INPUT_8312522A74}')
