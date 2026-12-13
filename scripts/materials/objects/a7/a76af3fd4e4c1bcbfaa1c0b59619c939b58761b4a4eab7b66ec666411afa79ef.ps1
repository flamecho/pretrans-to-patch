$ErrorActionPreference = 'Stop'
Add-Type -Path '${PTP_INPUT_1528CD321E}'
. (Join-Path $PSScriptRoot 'managed_patch_helpers.ps1')
$aliasSource = Join-Path $PSScriptRoot 'dec\Media\Managed\Assembly-CSharp.dll'
$aliasTest = Join-Path $PSScriptRoot 'body_history_alias_test.dll'
$aliasMap = [ordered]@{
    '伊织' = '伊織'; '露西' = 'ルーシー'; '伊耶须' = 'イエス'; '步梦' = '歩夢'
    '？？？%伊织' = '？？？%伊織'; '？？？%露西' = '？？？%ルーシー'
    '？？？%伊耶须' = '？？？%イエス'; '？？？%步梦' = '？？？%歩夢'
}
$sourceModule = [dnlib.DotNet.ModuleDefMD]::Load($aliasSource)
try {
    $patchLedger = Add-HistoryAliasPatch -Module $sourceModule -sourceAliasMap $aliasMap
    $sourceModule.Write($aliasTest)
    $patchLedger | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'body_history_alias_test_ledger.json') -Encoding utf8
} finally { $sourceModule.Dispose() }

function Get-BodySignature($method) {
    if (-not $method.HasBody) { return '' }
    $instructions = $method.Body.Instructions
    $lines = foreach ($instruction in $instructions) {
        $operand = $instruction.Operand
        if ($null -eq $operand) { $operand = '' }
        elseif ($operand -is [dnlib.DotNet.Emit.Instruction]) { $operand = 'branch:' + $instructions.IndexOf($operand) }
        elseif ($operand -is [dnlib.DotNet.Emit.Instruction[]]) { $operand = 'switch:' + (($operand | ForEach-Object { $instructions.IndexOf($_) }) -join ',') }
        elseif ($operand -is [dnlib.DotNet.Emit.Local]) { $operand = 'local:' + $operand.Index }
        elseif ($operand -is [dnlib.DotNet.Parameter]) { $operand = 'parameter:' + $operand.Index }
        else { $operand = [string]$operand }
        $instruction.OpCode.Name + ' ' + $operand
    }
    return ($lines -join "`n")
}

$sourceModule = [dnlib.DotNet.ModuleDefMD]::Load($aliasSource)
$resultModule = [dnlib.DotNet.ModuleDefMD]::Load($aliasTest)
try {
    $originalMethods = @{}
    foreach ($type in $sourceModule.GetTypes()) {
        foreach ($method in $type.Methods) { $originalMethods[$method.FullName] = $method }
    }
    $changed = [System.Collections.Generic.List[string]]::new()
    $added = [System.Collections.Generic.List[string]]::new()
    foreach ($type in $resultModule.GetTypes()) {
        foreach ($method in $type.Methods) {
            if (-not $originalMethods.ContainsKey($method.FullName)) { $added.Add($method.FullName); continue }
            if ((Get-BodySignature $originalMethods[$method.FullName]) -cne (Get-BodySignature $method)) { $changed.Add($method.FullName) }
        }
    }
    if ($changed.Count -ne 1 -or $changed[0] -notmatch 'Scenes\.HistoryScene::SetHistoryParts\(') { throw 'Unexpected original methods changed.' }
    if ($added.Count -ne 1 -or $added[0] -notmatch '__TYB_ZH_ToHistoryLookup') { throw 'Unexpected helper method set.' }
    $historyType = @($resultModule.GetTypes() | Where-Object FullName -EQ 'Scenes.HistoryScene')[0]
    $target = @($historyType.Methods | Where-Object Name -EQ 'SetHistoryParts')[0]
    $helper = @($historyType.Methods | Where-Object Name -EQ '__TYB_ZH_ToHistoryLookup')[0]
    $original = $originalMethods[$target.FullName]
    if ($target.Body.Instructions.Count -ne $original.Body.Instructions.Count + 1) { throw 'Expected one injected call.' }
    $calls = @($target.Body.Instructions | Where-Object { $_.OpCode.Code -eq [dnlib.DotNet.Emit.Code]::Call -and [string]$_.Operand -match '__TYB_ZH_ToHistoryLookup' })
    if ($calls.Count -ne 1) { throw 'Expected exactly one helper call.' }
    $site = $target.Body.Instructions.IndexOf($calls[0])
    if ($target.Body.Instructions[$site - 1].OpCode.Code -ne [dnlib.DotNet.Emit.Code]::Ldarg_3 -or
        [string]$target.Body.Instructions[$site + 1].Operand -ne 'System.Boolean System.String::Equals(System.String)') { throw 'Lookup helper was not placed only at comparison.' }
    $aliasStrings = @($helper.Body.Instructions | Where-Object OpCode -EQ ([dnlib.DotNet.Emit.OpCodes]::Ldstr) | ForEach-Object Operand)
    if ($aliasStrings.Count -ne 2 * $aliasMap.Count) { throw 'Unexpected number of alias literals.' }
    foreach ($key in $aliasMap.Keys) {
        if ($key -notin $aliasStrings -or $aliasMap[$key] -notin $aliasStrings) { throw 'Alias missing after reload.' }
    }
    [pscustomobject]@{
        source_sha256 = (Get-FileHash -LiteralPath $aliasSource -Algorithm SHA256).Hash.ToLowerInvariant()
        test_sha256 = (Get-FileHash -LiteralPath $aliasTest -Algorithm SHA256).Hash.ToLowerInvariant()
        original_methods = $originalMethods.Count
        changed_original_methods = @($changed)
        added_methods = @($added)
        injected_calls = 1
        aliases_verified = $aliasMap.Count
        source_history_tables_unchanged = $true
        source_display_path_unchanged = $true
        tested_by_loading_game = $false
    } | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'body_history_alias_readback.json') -Encoding utf8
    Write-Output "PASS: aliases $($aliasMap.Count), original methods $($originalMethods.Count), one comparator call added, one private helper added."
} finally { $sourceModule.Dispose(); $resultModule.Dispose() }
