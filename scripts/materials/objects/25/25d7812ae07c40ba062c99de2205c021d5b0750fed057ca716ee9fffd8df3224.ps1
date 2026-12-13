$ErrorActionPreference = 'Stop'
Add-Type -Path '${PTP_INPUT_271FF5F872}'
$taskRoot = $PSScriptRoot
$sourcePath = Join-Path $taskRoot 'dec\Media\Managed\Assembly-CSharp.dll'
$module = [dnlib.DotNet.ModuleDefMD]::Load($sourcePath)
$raw = [IO.File]::ReadAllBytes($sourcePath)
try {
    $rows = [Collections.Generic.List[object]]::new()
    foreach ($type in $module.GetTypes()) {
        foreach ($method in $type.Methods) {
            if (-not $method.HasBody) { continue }
            $fileOffset = [uint32]$module.Metadata.PEImage.ToFileOffset($method.RVA)
            $first = $raw[$fileOffset]
            if (($first -band 3) -eq 2) {
                $headerSize = 1
            } elseif (($first -band 3) -eq 3) {
                $headerSize = ([BitConverter]::ToUInt16($raw, $fileOffset) -shr 12) * 4
            } else { throw "Unexpected method body $($method.FullName)" }
            foreach ($instruction in $method.Body.Instructions) {
                if ($instruction.OpCode.Name -ne 'ldstr') { continue }
                $position = $fileOffset + $headerSize + [uint32]$instruction.Offset
                if ($raw[$position] -ne 0x72) { throw 'Not ldstr in source bytes' }
                $token = [BitConverter]::ToUInt32($raw, $position + 1)
                if (($token -shr 24) -ne 0x70) { throw 'Not a user string token' }
                $rows.Add([pscustomobject]@{
                    method_token = [uint32]$method.MDToken.Raw
                    method = $method.FullName
                    il_offset = [uint32]$instruction.Offset
                    file_offset = $position
                    us_token = $token
                    us_index = $token -band 0xFFFFFF
                    text = [string]$instruction.Operand
                })
            }
        }
    }
    $rows | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $taskRoot 'source_ldstr_token_inventory.json') -Encoding utf8
    Write-Output "Exported $($rows.Count) ldstr references, MVID $($module.Mvid)."
} finally { $module.Dispose() }
