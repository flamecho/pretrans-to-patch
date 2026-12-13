$ErrorActionPreference = 'Stop'
Add-Type -Path '${PTP_INPUT_5FD0CFEDEC}'
$taskRoot = Split-Path -Parent $PSScriptRoot
$module = [dnlib.DotNet.ModuleDefMD]::Load((Join-Path $taskRoot 'dec\Media\Managed\Assembly-CSharp.dll'))
try {
    $selectedTypes = @('Scenario.MapCommand','Scenes.AreaMapScene','Objects.Character','Objects.TextLetter','Scenes.HistoryScene')
    $selectedMethods = @('Initialize','.cctor','.ctor','SetWidth','SetName','Set_Name')
    $records = [Collections.Generic.List[object]]::new()
    foreach ($type in $module.GetTypes()) {
        foreach ($method in $type.Methods) {
            if (-not $method.HasBody) { continue }
            $keep = ($type.FullName -in $selectedTypes -and $method.Name.String -in $selectedMethods) -or ($type.FullName -eq 'Scenario.MapCommand')
            $hasKanaRead = $false
            foreach ($instruction in $method.Body.Instructions) {
                if ($null -ne $instruction.Operand -and ($instruction.Operand.ToString().EndsWith('Scenes.WordScene/TipsItem::kana') -or $instruction.Operand.ToString().Contains('PLACE_NAME_TABLE'))) { $hasKanaRead = $true }
            }
            if (-not $keep -and -not $hasKanaRead) { continue }
            $rows = foreach ($instruction in $method.Body.Instructions) {
                [pscustomobject]@{offset=[uint32]$instruction.Offset;op=$instruction.OpCode.Name;operand=if($null -ne $instruction.Operand){$instruction.Operand.ToString()}else{$null}}
            }
            $records.Add([pscustomobject]@{type=$type.FullName;method=$method.FullName;token=[uint32]$method.MDToken.Raw;instructions=@($rows)})
        }
    }
    $records | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'native_method_targets_il.json') -Encoding utf8
    Write-Output "Exported $($records.Count) exact native repair targets and all kana field consumers."
} finally { $module.Dispose() }
