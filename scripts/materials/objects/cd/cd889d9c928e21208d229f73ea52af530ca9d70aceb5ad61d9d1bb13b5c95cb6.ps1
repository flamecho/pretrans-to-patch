param(
    [string]$PlanName = 'managed_layout_plan.json',
    [string]$OutputPath = '',
    [string]$ReportName = 'managed_final_readback.json'
)
$ErrorActionPreference = 'Stop'
Add-Type -Path '${PTP_INPUT_2179163202}'
$taskRoot = $PSScriptRoot
$sourcePath = Join-Path $taskRoot 'dec\Media\Managed\Assembly-CSharp.dll'
if ([string]::IsNullOrEmpty($OutputPath)) { $OutputPath = Join-Path $taskRoot 'build\Media\Managed\Assembly-CSharp.dll' }
$plan = Get-Content -LiteralPath (Join-Path $taskRoot $PlanName) -Raw -Encoding utf8 | ConvertFrom-Json
$aliases = Get-Content -LiteralPath (Join-Path $taskRoot 'history_alias_map.json') -Raw -Encoding utf8 | ConvertFrom-Json -AsHashtable
$advance = Get-Content -LiteralPath (Join-Path $taskRoot 'font_advance_map.json') -Raw -Encoding utf8 | ConvertFrom-Json -AsHashtable
$source = [dnlib.DotNet.ModuleDefMD]::Load($sourcePath)
$output = [dnlib.DotNet.ModuleDefMD]::Load($outputPath)

function Assert-Equal($actual, $expected, [string]$label) {
    if ($actual -cne $expected) { throw "$label mismatch: expected <$expected>, got <$actual>" }
}

function Get-Operand($instruction, $logicalIndex) {
    $operand = $instruction.Operand
    if ($null -eq $operand) { return '' }
    if ($operand -is [dnlib.DotNet.Emit.Instruction]) {
        if (-not $logicalIndex.ContainsKey($operand)) { throw 'Branch to removed or external instruction.' }
        return 'branch:' + $logicalIndex[$operand]
    }
    if ($operand -is [dnlib.DotNet.Emit.Instruction[]]) {
        $indices = foreach ($target in $operand) {
            if (-not $logicalIndex.ContainsKey($target)) { throw 'Switch to removed or external instruction.' }
            $logicalIndex[$target]
        }
        return 'switch:' + ($indices -join ',')
    }
    if ($operand -is [dnlib.DotNet.Emit.Local]) { return 'local:' + $operand.Index }
    if ($operand -is [dnlib.DotNet.Parameter]) { return 'parameter:' + $operand.Index }
    return [string]$operand
}

function Get-Index($instructions) {
    $index = @{}
    for ($i = 0; $i -lt $instructions.Count; $i++) { $index[$instructions[$i]] = $i }
    return $index
}

function Get-EH($body, $index) {
    return (@(foreach ($handler in $body.ExceptionHandlers) {
        $positions = foreach ($name in @('TryStart','TryEnd','HandlerStart','HandlerEnd','FilterStart')) {
            $instruction = $handler.$name
            if ($null -eq $instruction) { -1 } else {
                if (-not $index.ContainsKey($instruction)) { throw 'Exception boundary points to injected/external instruction.' }
                $index[$instruction]
            }
        }
        [string]$handler.HandlerType + ':' + [string]$handler.CatchType + ':' + ($positions -join ',')
    }) -join '|')
}

try {
    $originalMethods = @{}
    $newMethods = @{}
    $sourceTypes = @($source.GetTypes())
    $outputTypes = @($output.GetTypes())
    $outputTypeMap = @{}
    foreach ($type in $outputTypes) { $outputTypeMap[$type.FullName] = $type }
    Assert-Equal ($outputTypes.FullName -join '|') ($sourceTypes.FullName -join '|') 'Type identities'
    foreach ($type in $sourceTypes) { foreach ($method in $type.Methods) { $originalMethods[$method.FullName] = $method } }
    foreach ($type in $outputTypes) { foreach ($method in $type.Methods) { $newMethods[$method.FullName] = $method } }
    Assert-Equal $newMethods.Count ($originalMethods.Count + 2) 'Method count'
    $added = @($newMethods.Keys | Where-Object { -not $originalMethods.ContainsKey($_) } | Sort-Object)
    Assert-Equal $added.Count 2 'Added helper count'
    if (@($added | Where-Object { $_ -notmatch '__TYB_ZH_(AtlasAreaWidth|ToHistoryLookup)' }).Count) { throw 'Unexpected added helper.' }

    $byToken = @{}
    $originalOffsets = @{}
    foreach ($method in $originalMethods.Values) {
        $token = [uint32]$method.MDToken.Raw
        $byToken[$token] = $method
        if ($method.HasBody) {
            $offsetIndex = @{}
            for ($i = 0; $i -lt $method.Body.Instructions.Count; $i++) { $offsetIndex[[uint32]$method.Body.Instructions[$i].Offset] = $i }
            $originalOffsets[$token] = $offsetIndex
        }
    }
    $expected = @{}
    foreach ($row in $plan) {
        $method = $byToken[[uint32]$row.method_token]
        $offsetIndex = $originalOffsets[[uint32]$row.method_token]
        if (-not $offsetIndex.ContainsKey([uint32]$row.il_offset)) { throw 'Source string selector missing.' }
        $index = $offsetIndex[[uint32]$row.il_offset]
        $key = $method.FullName + '|' + $index
        if ($expected.ContainsKey($key)) { throw 'Duplicate string selector.' }
        $expected[$key] = [string]$row.target
    }

    $changed = [System.Collections.Generic.List[string]]::new()
    $checkedStrings = 0
    $widthMethodName = 'System.Void Objects.TextLetter::SetWidth(System.Int32)'
    $historyMethodName = 'System.Void Scenes.HistoryScene::SetHistoryParts(SQLite.PreparedStatement,Scenes.HistoryDataParts,System.String,System.String,System.String,System.String,System.UInt32)'
    $methodCounter = 0
    foreach ($name in $originalMethods.Keys) {
        $a = $originalMethods[$name]; $b = $newMethods[$name]
        if ($null -eq $b) { throw "Original method removed: $name" }
        Assert-Equal ([uint32]$b.MDToken.Raw) ([uint32]$a.MDToken.Raw) "$name metadata token"
        Assert-Equal $b.HasBody $a.HasBody "$name body presence"
        Assert-Equal ([int]$b.Attributes) ([int]$a.Attributes) "$name attributes"
        Assert-Equal ([int]$b.ImplAttributes) ([int]$a.ImplAttributes) "$name implementation flags"
        if (-not $a.HasBody) { continue }
        $instructions = @($b.Body.Instructions)
        $injected = @()
        if ($name -eq $widthMethodName) {
            $site = @($instructions | Where-Object { [string]$_.Operand -match '__TYB_ZH_AtlasAreaWidth' })
            Assert-Equal $site.Count 1 'Width helper call'
            $callIndex = [array]::IndexOf($instructions, $site[0])
            Assert-Equal $instructions[$callIndex - 1].OpCode.Name 'ldarg.0' 'Width self argument'
            $injected = @($instructions[$callIndex - 1])
        }
        if ($name -eq $historyMethodName) {
            $site = @($instructions | Where-Object { [string]$_.Operand -match '__TYB_ZH_ToHistoryLookup' })
            Assert-Equal $site.Count 1 'History helper call'
            $callIndex = [array]::IndexOf($instructions, $site[0])
            Assert-Equal $instructions[$callIndex - 1].OpCode.Name 'ldarg.3' 'History exact argument'
            Assert-Equal ([string]$instructions[$callIndex + 1].Operand) 'System.Boolean System.String::Equals(System.String)' 'History comparator'
            $injected = @($site[0])
        }
        $filtered = if ($injected.Count) { @($instructions | Where-Object { $_ -notin $injected }) } else { $instructions }
        Assert-Equal $filtered.Count $a.Body.Instructions.Count "$name instruction count"
        $aIndex = Get-Index $a.Body.Instructions
        $bIndex = Get-Index $filtered
        $isChanged = ($injected.Count -gt 0)
        for ($i = 0; $i -lt $filtered.Count; $i++) {
            $old = $a.Body.Instructions[$i]; $new = $filtered[$i]
            $key = $name + '|' + $i
            if ($expected.ContainsKey($key)) {
                Assert-Equal $new.OpCode.Name 'ldstr' 'Translated field opcode'
                Assert-Equal ([string]$new.Operand) $expected[$key] 'Translated field literal'
                $checkedStrings++; $isChanged = $true
            } elseif ($name -eq $widthMethodName -and $old.Offset -eq 11) {
                Assert-Equal $new.OpCode.Name 'call' 'Width helper call opcode'
                Assert-Equal ([string]$new.Operand) 'System.Single Objects.TextLetter::__TYB_ZH_AtlasAreaWidth(System.Single,Objects.TextLetter)' 'Width helper target'
            } else {
                Assert-Equal $new.OpCode.Name $old.OpCode.Name "$name instruction $i opcode"
                Assert-Equal (Get-Operand $new $bIndex) (Get-Operand $old $aIndex) "$name instruction $i operand"
            }
        }
        Assert-Equal (@($b.Body.Variables | ForEach-Object { [string]$_.Type }) -join '|') (@($a.Body.Variables | ForEach-Object { [string]$_.Type }) -join '|') "$name locals"
        Assert-Equal $b.Body.InitLocals $a.Body.InitLocals "$name initlocals"
        Assert-Equal (Get-EH $b.Body $bIndex) (Get-EH $a.Body $aIndex) "$name exception boundaries"
        if ($isChanged) { $changed.Add($name) }
        $methodCounter++
        if ($methodCounter % 1000 -eq 0) { Write-Output "Verified $methodCounter method bodies; $checkedStrings selected literals." }
    }
    Assert-Equal $checkedStrings $plan.Count 'All scoped string replacements'

    $letterType = @($outputTypes | Where-Object FullName -EQ 'Objects.TextLetter')[0]
    $widthHelper = @($letterType.Methods | Where-Object Name -EQ '__TYB_ZH_AtlasAreaWidth')[0]
    if (-not $widthHelper.IsPrivate -or -not $widthHelper.IsStatic) { throw 'Width helper must be private static.' }
    $widthInstructions = $widthHelper.Body.Instructions
    Assert-Equal ($widthInstructions.OpCode.Name -join '|') 'ldstr|ldarg.1|ldfld|callvirt|conv.r4|ldc.r4|mul|ldarg.0|mul|ldc.r4|mul|ret' 'Width helper IL'
    Assert-Equal ([string]$widthInstructions[2].Operand) 'System.Char Objects.TextLetter::m_Character' 'Width character source'
    Assert-Equal ([string]$widthInstructions[3].Operand) 'System.Char System.String::get_Chars(System.Int32)' 'Width cmap index'
    Assert-Equal ([single]$widthInstructions[5].Operand) ([single](1.0/64)) 'Width unpack scale'
    Assert-Equal ([single]$widthInstructions[9].Operand) ([single](16.0/220)) 'Width native scale'
    $packed = [string]$widthInstructions[0].Operand
    Assert-Equal $packed.Length 65536 'Packed width table length'
    $maxQuantizationError = 0.0
    for ($i = 0; $i -lt 65536; $i++) {
        $value = if ($advance.ContainsKey([string]$i)) { [double]$advance[[string]$i] } else { 22.0 }
        $expectedPacked = [int][math]::Round($value * 64)
        Assert-Equal ([int][char]$packed[$i]) $expectedPacked "Width table codepoint $i"
        $maxQuantizationError = [math]::Max($maxQuantizationError, [math]::Abs(([int][char]$packed[$i])/64.0 - $value))
    }

    $historyType = @($outputTypes | Where-Object FullName -EQ 'Scenes.HistoryScene')[0]
    $historyHelper = @($historyType.Methods | Where-Object Name -EQ '__TYB_ZH_ToHistoryLookup')[0]
    if (-not $historyHelper.IsPrivate -or -not $historyHelper.IsStatic) { throw 'History helper must be private static.' }
    $aliasInstructions = @($historyHelper.Body.Instructions)
    Assert-Equal $aliasInstructions.Count (7 * $aliases.Count + 2) 'Alias IL count'
    $aliasIndex = 0
    foreach ($key in @($aliases.Keys | Sort-Object)) {
        $segment = $aliasInstructions[($aliasIndex * 7)..($aliasIndex * 7 + 6)]
        Assert-Equal ($segment.OpCode.Name -join '|') 'ldarg.0|ldstr|call|brfalse|ldstr|ret|nop' 'Alias helper IL'
        Assert-Equal ([string]$segment[1].Operand) $key 'Alias input'
        Assert-Equal ([string]$segment[2].Operand) 'System.Boolean System.String::op_Equality(System.String,System.String)' 'Alias exact equality call'
        Assert-Equal ([string]$segment[4].Operand) $aliases[$key] 'Alias original key'
        if (-not [object]::ReferenceEquals($segment[3].Operand, $segment[6])) { throw 'Alias branch target mismatch.' }
        $aliasIndex++
    }
    Assert-Equal ($aliasInstructions[-2..-1].OpCode.Name -join '|') 'ldarg.0|ret' 'Unknown-name passthrough'

    # Data-bearing members, initial values and original resources must survive unchanged.
    $fieldCount = 0
    foreach ($type in $sourceTypes) {
        $other = $outputTypeMap[$type.FullName]
        Assert-Equal ([uint32]$other.MDToken.Raw) ([uint32]$type.MDToken.Raw) 'Type metadata token'
        Assert-Equal (@($other.Fields.FullName) -join '|') (@($type.Fields.FullName) -join '|') 'Field identities'
        for ($i = 0; $i -lt $type.Fields.Count; $i++) {
            $a = $type.Fields[$i]; $b = $other.Fields[$i]
            Assert-Equal ([uint32]$b.MDToken.Raw) ([uint32]$a.MDToken.Raw) 'Field metadata token'
            Assert-Equal ([int]$b.Attributes) ([int]$a.Attributes) 'Field flags'
            $oldEncoded = if ($null -eq $a.InitialValue) { '' } else { [Convert]::ToBase64String([byte[]]$a.InitialValue) }
            $newEncoded = if ($null -eq $b.InitialValue) { '' } else { [Convert]::ToBase64String([byte[]]$b.InitialValue) }
            Assert-Equal $newEncoded $oldEncoded 'Field RVA data'
            Assert-Equal ([string]$b.Constant.Value) ([string]$a.Constant.Value) 'Field constant'
            $fieldCount++
        }
    }
    Assert-Equal $output.Resources.Count $source.Resources.Count 'Assembly resource count'
    Assert-Equal (@($output.GetAssemblyRefs().FullName) -join '|') (@($source.GetAssemblyRefs().FullName) -join '|') 'External assembly references'
    for ($i = 0; $i -lt $source.Resources.Count; $i++) {
        $a = $source.Resources[$i]; $b = $output.Resources[$i]
        Assert-Equal ([string]$b.Name) ([string]$a.Name) 'Resource identity'
        if ($a -is [dnlib.DotNet.EmbeddedResource]) {
            Assert-Equal ([Convert]::ToBase64String($b.CreateReader().ToArray())) ([Convert]::ToBase64String($a.CreateReader().ToArray())) 'Embedded resource bytes'
        }
    }
    $report = [ordered]@{
        source_sha256 = (Get-FileHash -LiteralPath $sourcePath -Algorithm SHA256).Hash.ToLowerInvariant()
        output_sha256 = (Get-FileHash -LiteralPath $outputPath -Algorithm SHA256).Hash.ToLowerInvariant()
        plan = $PlanName
        plan_sha256 = (Get-FileHash -LiteralPath (Join-Path $taskRoot $PlanName) -Algorithm SHA256).Hash.ToLowerInvariant()
        original_types = $sourceTypes.Count
        original_methods = $originalMethods.Count
        scoped_fields_verified = $checkedStrings
        default_name_initializers = @($plan | Where-Object source_op -EQ 'ldsfld').Count
        changed_original_methods = @($changed | Sort-Object)
        added_private_helpers = $added
        unchanged_fields_checked = $fieldCount
        resources_unchanged = $true
        original_metadata_tokens_preserved = $true
        external_dependencies_unchanged = $true
        branches_and_exception_regions_checked = $true
        history_aliases = $aliases
        packed_width_table_entries_verified = 65536
        packed_width_max_quantization_error_pixels = $maxQuantizationError
        runtime_tested = $false
    }
    $report | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $taskRoot $ReportName) -Encoding utf8
    Write-Output "PASS: $checkedStrings fields; $($originalMethods.Count) original methods; $fieldCount data fields; 65536 widths; $($aliases.Count) history aliases."
} finally { $source.Dispose(); $output.Dispose() }
