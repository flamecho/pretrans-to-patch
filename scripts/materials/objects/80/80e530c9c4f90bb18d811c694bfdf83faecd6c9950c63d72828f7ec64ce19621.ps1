$ErrorActionPreference = 'Stop'
Add-Type -Path '${PTP_INPUT_9B054D11E5}'
$path = '${PTP_INPUT_13C5847E52}'
$module = [dnlib.DotNet.ModuleDefMD]::Load($path)
try {
    $rows = [Collections.Generic.List[object]]::new()
    foreach ($type in $module.GetTypes()) {
        if (-not $type.FullName.StartsWith('System.Collections.Generic.List')) { continue }
        foreach ($method in $type.Methods) {
            if ($method.Name.String -notin @('Add', 'MoveNext', 'VerifyState')) { continue }
            if (-not $method.HasBody) { continue }
            $instructions = foreach ($instruction in $method.Body.Instructions) {
                [pscustomobject]@{
                    offset = [uint32]$instruction.Offset
                    op = $instruction.OpCode.Name
                    operand = if ($null -eq $instruction.Operand) { $null } else { $instruction.Operand.ToString() }
                }
            }
            $rows.Add([pscustomobject]@{
                signature = $method.FullName
                token = ('0x{0:x8}' -f $method.MDToken.Raw)
                instructions = @($instructions)
            })
        }
    }
    $rows | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'original_mscorlib_list_enumerator.json') -Encoding utf8
    Write-Output "Exported $($rows.Count) original mscorlib List methods."
} finally {
    $module.Dispose()
}
