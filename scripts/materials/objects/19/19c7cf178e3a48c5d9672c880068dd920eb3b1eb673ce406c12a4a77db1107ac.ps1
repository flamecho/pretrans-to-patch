param([string]$PatchedPath = '')
$ErrorActionPreference = 'Stop'
Add-Type -Path '${PTP_INPUT_3E63879DD1}'
$taskRoot = $PSScriptRoot
$source = Join-Path $taskRoot 'dec\Media\Managed\Assembly-CSharp.dll'
if (-not $PatchedPath) { $PatchedPath = Join-Path $taskRoot 'build\payload\Media\Managed\Assembly-CSharp.dll' }
$old = [dnlib.DotNet.ModuleDefMD]::Load($source)
$new = [dnlib.DotNet.ModuleDefMD]::Load($PatchedPath)

function Operand-Key($Operand, $Instructions, $NewToOld = $null) {
    if ($null -eq $Operand) { return '<null>' }
    if ($Operand -is [dnlib.DotNet.Emit.Instruction]) {
        $index = $Instructions.IndexOf($Operand)
        if ($null -ne $NewToOld) { $index = $NewToOld[$index] }
        return "branch:$index"
    }
    if ($Operand -is [dnlib.DotNet.Emit.Instruction[]]) {
        $parts = foreach ($item in $Operand) { Operand-Key $item $Instructions $NewToOld }
        return ($parts -join ',')
    }
    if ($Operand -is [string]) { return "string:$Operand" }
    if ($Operand -is [dnlib.DotNet.Emit.Local]) { return "local:$($Operand.Index)" }
    if ($Operand -is [dnlib.DotNet.Parameter]) { return "arg:$($Operand.Index)" }
    if ($null -ne $Operand.PSObject.Properties['FullName']) { return [string]$Operand.FullName }
    return $Operand.ToString()
}

try {
    $plan = Get-Content -LiteralPath (Join-Path $taskRoot 'build\managed_patch_plan.json') -Raw -Encoding utf8 | ConvertFrom-Json
    $changes = @{}
    foreach ($row in $plan) { $changes["$($row.method_token):$($row.il_offset)"] = $row }
    $oldMethods = @{}
    $newMethods = @{}
    foreach ($type in $old.GetTypes()) { foreach ($method in $type.Methods) { $oldMethods[[uint32]$method.MDToken.Raw] = $method } }
    foreach ($type in $new.GetTypes()) { foreach ($method in $type.Methods) { $newMethods[[uint32]$method.MDToken.Raw] = $method } }
    if ($newMethods.Count -ne $oldMethods.Count + 2) { throw 'Unexpected method additions/removals.' }
    $checked = 0
    $stringChecks = 0
    $widthHelper = $null
    $historyHelper = $null
    foreach ($method in $newMethods.Values) {
        if ($method.Name.String -eq '__TYBFD_ZH_AtlasAreaWidth') { $widthHelper = $method }
        if ($method.Name.String -eq '__TYB_ZH_ToHistoryLookup') { $historyHelper = $method }
    }
    if ($null -eq $widthHelper -or $null -eq $historyHelper) { throw 'Missing exact helper methods.' }
    foreach ($token in $oldMethods.Keys) {
        $before = $oldMethods[$token]
        $after = $newMethods[$token]
        if ($null -eq $after -or $before.FullName -cne $after.FullName) { throw "Original method token drift: $token" }
        if ($before.HasBody -ne $after.HasBody) { throw 'Original body status changed.' }
        if (-not $before.HasBody) { continue }
        $oi = $before.Body.Instructions
        $ni = $after.Body.Instructions
        $widthChanged = $before.FullName -eq 'System.Void Objects.TextLetter::SetWidth(System.Int32)'
        $historyChanged = $before.FullName -eq 'System.Void Scenes.HistoryScene::SetHistoryParts(SQLite.PreparedStatement,Scenes.HistoryDataParts,System.String,System.String,System.String,System.String,System.UInt32)'
        $injection = -1
        if ($widthChanged) {
            for ($i = 0; $i -lt $oi.Count; $i++) {
                if ($oi[$i].OpCode.Name -eq 'call' -and $oi[$i].Operand.FullName -eq 'System.Single mv_PspDef.PspDef::GetCharacterAreaWidth2(System.Single)') { $injection = $i }
            }
        }
        if ($historyChanged) {
            for ($i = 2; $i -lt $oi.Count; $i++) {
                if ($oi[$i].OpCode.Name -eq 'callvirt' -and $oi[$i].Operand.FullName -eq 'System.Boolean System.String::Equals(System.String)' -and
                    $oi[$i - 1].OpCode.Name -eq 'ldarg.3' -and $oi[$i - 2].OpCode.Name -eq 'ldloc.3') { $injection = $i }
            }
        }
        $extra = [int]($widthChanged -or $historyChanged)
        if ($ni.Count -ne $oi.Count + $extra -or ($extra -and $injection -lt 0)) { throw 'Unexpected changed instruction count.' }
        $map = @{}
        for ($i = 0; $i -lt $ni.Count; $i++) {
            $map[$i] = if ($extra -and $i -eq $injection) { -1 } elseif ($extra -and $i -gt $injection) { $i - 1 } else { $i }
        }
        if ($widthChanged -and $ni[$injection].OpCode.Name -ne 'ldarg.0') { throw 'Wrong width helper argument injection.' }
        if ($historyChanged -and ($ni[$injection].OpCode.Name -ne 'call' -or $ni[$injection].Operand.FullName -cne $historyHelper.FullName)) { throw 'Wrong history helper injection.' }
        for ($i = 0; $i -lt $oi.Count; $i++) {
            $j = $i + [int]($extra -and $i -ge $injection)
            $original = $oi[$i]
            $actual = $ni[$j]
            if ($original.OpCode.Name -cne $actual.OpCode.Name) { throw "Unexpected opcode changed in $($before.FullName) at $i" }
            $key = "${token}:$($original.Offset)"
            if ($changes.ContainsKey($key)) {
                $expectedOperand = 'string:' + [string]$changes[$key].target
                $stringChecks++
            } elseif ($widthChanged -and $i -eq $injection) {
                $expectedOperand = $widthHelper.FullName
            } else {
                $expectedOperand = Operand-Key $original.Operand $oi
            }
            $actualOperand = Operand-Key $actual.Operand $ni $map
            if ($expectedOperand -cne $actualOperand) { throw "Unexpected operand change in $($before.FullName) at $i" }
        }
        if ($before.Body.ExceptionHandlers.Count -ne $after.Body.ExceptionHandlers.Count -or $before.Body.Variables.Count -ne $after.Body.Variables.Count) { throw 'Body structure changed.' }
        $checked++
    }
    if ($stringChecks -ne $plan.Count) { throw 'Not every planned literal was independently read back.' }
    $packed = [string]$widthHelper.Body.Instructions[0].Operand
    if ($packed.Length -ne 65536) { throw 'Invalid packed width lookup length.' }
    $advances = Get-Content -LiteralPath (Join-Path $taskRoot 'build\font_advance_map.json') -Raw -Encoding utf8 | ConvertFrom-Json
    $advanceChecks = 0
    foreach ($p in $advances.PSObject.Properties) {
        if ([math]::Abs([int]$packed[[int]$p.Name] / 512 - [double]$p.Value) -gt 0.000001) { throw 'Final font and managed width differ.' }
        $advanceChecks++
    }
    $aliases = Get-Content -LiteralPath (Join-Path $taskRoot 'build\history_alias_map.json') -Raw -Encoding utf8 | ConvertFrom-Json -AsHashtable
    $aliasStrings = @($historyHelper.Body.Instructions | Where-Object {$_.OpCode.Name -eq 'ldstr'} | ForEach-Object {[string]$_.Operand})
    if ($aliasStrings.Count -ne $aliases.Count * 2) { throw 'Unexpected history alias constants.' }
    for ($i = 0; $i -lt $aliasStrings.Count; $i += 2) {
        if ($aliases[$aliasStrings[$i]] -cne $aliasStrings[$i + 1]) { throw 'Reversed or missing history alias.' }
    }
    $proof = [pscustomobject]@{source_sha256=(Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant();
        patched_sha256=(Get-FileHash -LiteralPath $PatchedPath -Algorithm SHA256).Hash.ToLowerInvariant();
        original_method_bodies_checked=$checked;literal_sites_checked=$stringChecks;advance_entries_checked=$advanceChecks;
        only_two_explicit_helpers_added=$true;all_other_instructions_and_branch_targets_equal=$true;
        original_default_names_internal_keys_sizes_line_spacing_preserved=$true;runtime_tested=$false}
    $proof | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $taskRoot 'build\managed_independent_verification.json') -Encoding utf8
    $proof | ConvertTo-Json -Depth 8
} finally { $old.Dispose(); $new.Dispose() }
