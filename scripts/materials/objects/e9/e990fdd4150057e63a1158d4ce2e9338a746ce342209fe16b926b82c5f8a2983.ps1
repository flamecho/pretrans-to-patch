$ErrorActionPreference = 'Stop'
Add-Type -Path '${PTP_INPUT_B106D8862D}'
$out = $PSScriptRoot
$old = Split-Path -Parent $out
$sourcePath = Join-Path $old 'dec\Media\Managed\Assembly-CSharp.dll'
$module = [dnlib.DotNet.ModuleDefMD]::Load($sourcePath)
$raw = [IO.File]::ReadAllBytes($sourcePath)
try {
    $rows = [Collections.Generic.List[object]]::new()
    $methods = [Collections.Generic.List[object]]::new()
    $legacyReferences = [Collections.Generic.List[object]]::new()
    $plan = Get-Content -LiteralPath (Join-Path $old 'build\managed_patch_plan.json') -Raw -Encoding utf8 | ConvertFrom-Json
    $plannedTokens = @{}
    foreach ($row in $plan) { $plannedTokens[[uint32]$row.method_token] = $true }
    foreach ($type in $module.GetTypes()) {
        foreach ($method in $type.Methods) {
            if (-not $method.HasBody) { continue }
            $token = [uint32]$method.MDToken.Raw
            $fileOffset = [uint32]$module.Metadata.PEImage.ToFileOffset($method.RVA)
            $first = $raw[$fileOffset]
            if (($first -band 3) -eq 2) { $headerSize = 1 }
            elseif (($first -band 3) -eq 3) { $headerSize = ([BitConverter]::ToUInt16($raw, $fileOffset) -shr 12) * 4 }
            else { throw 'Unexpected original method header' }
            $body = [Collections.Generic.List[object]]::new()
            foreach ($instruction in $method.Body.Instructions) {
                if ($instruction.OpCode.Name -eq 'ldstr') {
                    $position = $fileOffset + $headerSize + [uint32]$instruction.Offset
                    if ($raw[$position] -ne 0x72) { throw 'Original byte is not ldstr' }
                    $strToken = [BitConverter]::ToUInt32($raw, $position + 1)
                    $rows.Add([pscustomobject]@{method_token=$token;method=$method.FullName;owner=$type.FullName;il_offset=[uint32]$instruction.Offset;file_offset=$position;us_index=($strToken -band 0xFFFFFF);text=[string]$instruction.Operand})
                }
                $operand = $instruction.Operand
                if ($null -ne $operand -and $operand -is [dnlib.DotNet.IMemberRef]) {
                    $ownerType = $operand.DeclaringType
                    if ($null -ne $ownerType -and $ownerType.FullName -match '^Sqt\.tips(?:_|$)' -and $type.FullName -notmatch '^Sqt\.tips(?:_|$)') {
                        $legacyReferences.Add([pscustomobject]@{caller=$method.FullName;il_offset=[uint32]$instruction.Offset;target=$operand.FullName})
                    }
                }
                if ($plannedTokens.ContainsKey($token) -or ($type.FullName -match '^Sqt\.' -and $type.FullName -match 'keyvalue$')) {
                    $operandText = if ($null -eq $operand) { $null } else { [string]$operand }
                    $body.Add([pscustomobject]@{offset=[uint32]$instruction.Offset;op=$instruction.OpCode.Name;operand=$operandText})
                }
            }
            $lastInstruction = $method.Body.Instructions[$method.Body.Instructions.Count - 1]
            $codeSize = [uint32]$lastInstruction.Offset + [uint32]$lastInstruction.GetSize()
            $methods.Add([pscustomobject]@{token=$token;owner=$type.FullName;signature=$method.FullName;rva=[uint32]$method.RVA;file_offset=$fileOffset;header_size=$headerSize;code_size=$codeSize;instructions=@($body.ToArray())})
        }
    }
    $rows.ToArray() | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $out 'source_ldstr_inventory.json') -Encoding utf8
    $methods.ToArray() | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $out 'source_method_headers.json') -Encoding utf8
    [pscustomobject]@{mvid=[string]$module.Mvid;type_count=@($module.GetTypes()).Count;method_count=$module.Metadata.TablesStream.MethodTable.Rows;external_legacy_references=@($legacyReferences.ToArray())} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $out 'source_metadata_lock.json') -Encoding utf8
    Write-Output "Exported $($rows.Count) original ldstr sites, $($methods.Count) bodies; unmodified MVID $($module.Mvid)."
} finally { $module.Dispose() }
