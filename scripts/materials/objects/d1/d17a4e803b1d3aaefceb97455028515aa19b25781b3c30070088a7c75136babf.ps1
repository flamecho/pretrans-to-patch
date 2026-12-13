$ErrorActionPreference = 'Stop'
$digitInspectionHelper = Get-Content -LiteralPath '${PTP_INPUT_070C48A6A1}' -Raw -Encoding UTF8
Add-Type -TypeDefinition $digitInspectionHelper -ReferencedAssemblies System.Drawing
[DigitFontNative]::DecompressLzsFile('${PTP_INPUT_BE3E40E349}','${PTP_INPUT_7CF9942A2D}')
