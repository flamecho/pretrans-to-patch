param([string]$PlanName = 'managed_translation_plan.json')
$ErrorActionPreference = 'Stop'
Add-Type -Path '${PTP_INPUT_C0D227C126}'
$taskRoot = $PSScriptRoot
. (Join-Path $taskRoot 'managed_patch_helpers.ps1')
$source = Join-Path $taskRoot 'dec\Media\Managed\Assembly-CSharp.dll'
$destination = Join-Path $taskRoot 'build\Media\Managed\Assembly-CSharp.dll'
$expectedSourceSha256 = 'eb9a3ee10ce1caa7a4701508eaa79e94853f9fe2ac981eb4b980a7c716c1b472'
if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant() -cne $expectedSourceSha256) { throw 'Unsupported source Assembly-CSharp.dll SHA-256.' }
New-Item -ItemType Directory -Path (Split-Path -Parent $destination) -Force | Out-Null
$module = [dnlib.DotNet.ModuleDefMD]::Load($source)
try {
    $methods = @{}
    foreach ($type in $module.GetTypes()) { foreach ($method in $type.Methods) { $methods[[uint32]$method.MDToken.Raw] = $method } }
    $instructionMap = @{}
    foreach ($token in $methods.Keys) {
        if (-not $methods[$token].HasBody) { continue }
        $offsets = @{}
        foreach ($instruction in $methods[$token].Body.Instructions) { $offsets[[uint32]$instruction.Offset] = $instruction }
        $instructionMap[$token] = $offsets
    }
    $ledger = [System.Collections.Generic.List[object]]::new()
    $plan = Get-Content -LiteralPath (Join-Path $taskRoot $PlanName) -Raw -Encoding utf8 | ConvertFrom-Json
    foreach ($row in $plan) {
        $method = $methods[[uint32]$row.method_token]
        if ($null -eq $method -or -not $method.HasBody) { throw "Missing source method $($row.method_token)" }
        $instruction = $instructionMap[[uint32]$row.method_token][[uint32]$row.il_offset]
        if ($null -eq $instruction) { throw "Missing exact source IL $($row.method_token):$($row.il_offset)" }
        $oldOp = $instruction.OpCode.Name
        $oldValue = if ($null -eq $instruction.Operand) { $null } else { $instruction.Operand.ToString() }
        $expectedOp = if ($row.source_op) { [string]$row.source_op } else { 'ldstr' }
        $expectedValue = if ($row.source_operand) { [string]$row.source_operand } else { [string]$row.source }
        if ($oldOp -ne $expectedOp -or $oldValue -cne $expectedValue) { throw "Unexpected source IL $($row.method_token):$($row.il_offset)" }
        $instruction.OpCode = [dnlib.DotNet.Emit.OpCodes]::Ldstr
        $instruction.Operand = [string]$row.target
        $ledger.Add([pscustomobject]@{method_token=$row.method_token;il_offset=$row.il_offset;source_op=$oldOp;source=$oldValue;target=$row.target})
    }

    # Use the frozen atlas's complete advance table, so placement and measuring agree.
    $advanceMap = Get-Content -LiteralPath (Join-Path $taskRoot 'font_advance_map.json') -Raw -Encoding utf8 | ConvertFrom-Json
    $packed = [char[]]::new(65536)
    for ($index=0;$index -lt 65536;$index++) { $packed[$index] = [char](22*64) }
    foreach ($property in $advanceMap.PSObject.Properties) {
        $codepoint = [int]$property.Name
        $scaled = [int][math]::Round([double]$property.Value*64)
        if ($scaled -lt 0 -or $scaled -gt 65535) { throw 'Advance exceeds packed integer range.' }
        $packed[$codepoint] = [char]$scaled
    }
    $packedString = -join $packed
    $letter = @($module.GetTypes() | Where-Object { $_.FullName -eq 'Objects.TextLetter' })[0]
    $character = @($letter.Fields | Where-Object { $_.Name.String -eq 'm_Character' })[0]
    $widthMethod = @($letter.Methods | Where-Object { $_.Name.String -eq 'SetWidth' })[0]
    $oldCall = @($widthMethod.Body.Instructions | Where-Object { $_.Offset -eq 11 })[0]
    if ($oldCall.Operand.FullName -ne 'System.Single mv_PspDef.PspDef::GetCharacterAreaWidth2(System.Single)') { throw 'Unexpected original width consumer.' }
    $charsRef = @($module.GetMemberRefs() | Where-Object { $_.FullName -eq 'System.Char System.String::get_Chars(System.Int32)' } | Select-Object -First 1)[0]
    if ($null -eq $charsRef) { throw 'Missing original string indexing reference.' }
    $letterSignature = [dnlib.DotNet.ClassSig]::new([dnlib.DotNet.ITypeDefOrRef]$letter)
    $signature = [dnlib.DotNet.MethodSig]::CreateStatic($module.CorLibTypes.Single,$module.CorLibTypes.Single,$letterSignature)
    $attributes = [dnlib.DotNet.MethodAttributes]::Private -bor [dnlib.DotNet.MethodAttributes]::Static -bor [dnlib.DotNet.MethodAttributes]::HideBySig
    $helper = [dnlib.DotNet.MethodDefUser]::new('__TYB_ZH_AtlasAreaWidth',$signature,[dnlib.DotNet.MethodImplAttributes]::IL,$attributes)
    $helper.Body = [dnlib.DotNet.Emit.CilBody]::new()
    $helper.Body.MaxStack=3
    $ilist=$helper.Body.Instructions
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldstr,$packedString))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldarg_1))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldfld,[dnlib.DotNet.IField]$character))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Callvirt,[dnlib.DotNet.IMethod]$charsRef))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Conv_R4))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldc_R4,[single](1.0/64)))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Mul))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldarg_0))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Mul))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldc_R4,[single](16.0/220)))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Mul))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ret))
    $letter.Methods.Add($helper)
    $callIndex=$widthMethod.Body.Instructions.IndexOf($oldCall)
    $widthMethod.Body.Instructions.Insert($callIndex,[dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldarg_0))
    $oldCall.Operand=[dnlib.DotNet.IMethod]$helper

    $aliasMap=Get-Content -LiteralPath (Join-Path $taskRoot 'history_alias_map.json') -Raw -Encoding utf8 | ConvertFrom-Json -AsHashtable
    $aliasLedger=Add-HistoryAliasPatch -Module $module -sourceAliasMap $aliasMap
    $options=[dnlib.DotNet.Writer.ModuleWriterOptions]::new($module)
    $options.MetadataOptions.Flags=[dnlib.DotNet.Writer.MetadataFlags]::PreserveAll
    $module.Write($destination,$options)
    $ledger | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $taskRoot 'managed_patch_ledger.json') -Encoding utf8
    $aliasLedger | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $taskRoot 'history_alias_patch_ledger.json') -Encoding utf8
    Write-Output "Saved translated managed assembly: $($ledger.Count) scoped strings, atlas width and history lookup helpers."
} finally { $module.Dispose() }
