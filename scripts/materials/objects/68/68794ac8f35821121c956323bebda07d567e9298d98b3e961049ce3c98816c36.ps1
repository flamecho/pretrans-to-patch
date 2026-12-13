$ErrorActionPreference = 'Stop'
Add-Type -Path '${PTP_INPUT_09C278835E}'
$taskRoot = $PSScriptRoot
. (Join-Path $taskRoot 'managed_patch_helpers.ps1')
$source = Join-Path $taskRoot 'dec\Media\Managed\Assembly-CSharp.dll'
$destination = Join-Path $taskRoot 'build\payload\Media\Managed\Assembly-CSharp.dll'
$sourceLock = Get-Content -LiteralPath (Join-Path $taskRoot 'translation\source_dll_lock.json') -Raw -Encoding utf8 | ConvertFrom-Json
if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant() -cne $sourceLock.sha256) {
    throw 'Original FD managed assembly does not match the frozen source hash.'
}
$pending = Get-Content -LiteralPath (Join-Path $taskRoot 'build\managed_layout_pending.json') -Raw -Encoding utf8 | ConvertFrom-Json
if ($null -ne $pending -and @($pending).Count -ne 0) { throw 'Managed layout remains unresolved.' }
New-Item -ItemType Directory -Path (Split-Path -Parent $destination) -Force | Out-Null
$module = [dnlib.DotNet.ModuleDefMD]::Load($source)
try {
    $methods = @{}
    $instructionMap = @{}
    foreach ($type in $module.GetTypes()) {
        foreach ($method in $type.Methods) {
            $token = [uint32]$method.MDToken.Raw
            $methods[$token] = $method
            if ($method.HasBody) {
                $offsets = @{}
                foreach ($instruction in $method.Body.Instructions) { $offsets[[uint32]$instruction.Offset] = $instruction }
                $instructionMap[$token] = $offsets
            }
        }
    }
    $plan = Get-Content -LiteralPath (Join-Path $taskRoot 'build\managed_patch_plan.json') -Raw -Encoding utf8 | ConvertFrom-Json
    $ledger = [System.Collections.Generic.List[object]]::new()
    foreach ($row in $plan) {
        $method = $methods[[uint32]$row.method_token]
        if ($null -eq $method -or -not $method.HasBody) { throw 'Missing source method.' }
        if ($method.DeclaringType.FullName -cne $row.owner) { throw 'Source type changed.' }
        $instruction = $instructionMap[[uint32]$row.method_token][[uint32]$row.il_offset]
        if ($null -eq $instruction -or $instruction.OpCode.Name -cne 'ldstr' -or [string]$instruction.Operand -cne [string]$row.source) {
            throw "Exact source literal mismatch: $($row.owner) at $($row.il_offset)"
        }
        $instruction.Operand = [string]$row.target
        $ledger.Add([pscustomobject]@{method_token=$row.method_token;il_offset=$row.il_offset;source=$row.source;target=$row.target})
    }

    $advanceMap = Get-Content -LiteralPath (Join-Path $taskRoot 'build\font_advance_map.json') -Raw -Encoding utf8 | ConvertFrom-Json
    $packed = [char[]]::new(65536)
    for ($index = 0; $index -lt 65536; $index++) { $packed[$index] = [char](22 * 512) }
    foreach ($property in $advanceMap.PSObject.Properties) {
        $codepoint = [int]$property.Name
        $scaled = [math]::Round([double]$property.Value * 512)
        if ($codepoint -lt 0 -or $codepoint -gt 65535 -or $scaled -lt 0 -or $scaled -gt 65535) { throw 'Unsupported packed advance.' }
        if ([math]::Abs($scaled / 512 - [double]$property.Value) -gt 0.000001) { throw 'Packing would change approved advance.' }
        $packed[$codepoint] = [char][int]$scaled
    }
    $packedString = -join $packed
    $letter = @($module.GetTypes() | Where-Object { $_.FullName -eq 'Objects.TextLetter' })
    if ($letter.Count -ne 1) { throw 'Expected one actual FD TextLetter type.' }
    $letter = $letter[0]
    $character = @($letter.Fields | Where-Object { $_.Name.String -eq 'm_Character' })[0]
    $widthMethods = @($letter.Methods | Where-Object { $_.FullName -eq 'System.Void Objects.TextLetter::SetWidth(System.Int32)' })
    if ($widthMethods.Count -ne 1) { throw 'Unexpected FD width method signature.' }
    $widthMethod = $widthMethods[0]
    $originalInstructions = @($widthMethod.Body.Instructions)
    $originalCalls = @($originalInstructions | Where-Object {
        $_.OpCode.Name -eq 'call' -and $null -ne $_.Operand -and
        $_.Operand.FullName -eq 'System.Single mv_PspDef.PspDef::GetCharacterAreaWidth2(System.Single)'
    })
    if ($originalCalls.Count -ne 1 -or $originalCalls[0].Offset -ne 11) { throw 'Unexpected original FD width call.' }
    $oldCall = $originalCalls[0]
    $callIndex = $widthMethod.Body.Instructions.IndexOf($oldCall)
    if ($originalInstructions[$callIndex - 1].OpCode.Name -ne 'conv.r4' -or
        $originalInstructions[$callIndex + 1].Operand.FullName -ne 'System.Single Objects.TextLetter::m_CharAreaWidth') {
        throw 'Width consumer stack/field assertion failed.'
    }
    $charsRef = @($module.GetMemberRefs() | Where-Object { $_.FullName -eq 'System.Char System.String::get_Chars(System.Int32)' } | Select-Object -First 1)[0]
    if ($null -eq $charsRef -or $null -eq $character) { throw 'Missing original character accessor.' }
    $signature = [dnlib.DotNet.MethodSig]::CreateStatic($module.CorLibTypes.Single, $module.CorLibTypes.Single,
        [dnlib.DotNet.ClassSig]::new([dnlib.DotNet.ITypeDefOrRef]$letter))
    $attributes = [dnlib.DotNet.MethodAttributes]::Private -bor [dnlib.DotNet.MethodAttributes]::Static -bor [dnlib.DotNet.MethodAttributes]::HideBySig
    $helper = [dnlib.DotNet.MethodDefUser]::new('__TYBFD_ZH_AtlasAreaWidth', $signature, [dnlib.DotNet.MethodImplAttributes]::IL, $attributes)
    $helper.Body = [dnlib.DotNet.Emit.CilBody]::new()
    $helper.Body.MaxStack = 3
    $ilist = $helper.Body.Instructions
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldstr, $packedString))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldarg_1))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldfld, [dnlib.DotNet.IField]$character))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Callvirt, [dnlib.DotNet.IMethod]$charsRef))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Conv_R4))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldc_R4, [single](1.0 / 512)))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Mul))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldarg_0))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Mul))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldc_R4, [single](16.0 / 220)))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Mul))
    $ilist.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ret))
    $letter.Methods.Add($helper)
    $widthMethod.Body.Instructions.Insert($callIndex, [dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldarg_0))
    $oldCall.Operand = [dnlib.DotNet.IMethod]$helper

    $aliases = Get-Content -LiteralPath (Join-Path $taskRoot 'build\history_alias_map.json') -Raw -Encoding utf8 | ConvertFrom-Json -AsHashtable
    $aliasLedger = Add-HistoryAliasPatch -Module $module -sourceAliasMap $aliases
    $options = [dnlib.DotNet.Writer.ModuleWriterOptions]::new($module)
    $options.MetadataOptions.Flags = [dnlib.DotNet.Writer.MetadataFlags]::PreserveAll
    $module.Write($destination, $options)
    $ledger | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $taskRoot 'build\managed_patch_ledger.json') -Encoding utf8
    $aliasLedger | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $taskRoot 'build\history_alias_patch_ledger.json') -Encoding utf8
    [pscustomobject]@{method=$widthMethod.FullName;original_call_offset=11;helper=$helper.FullName;packed_scale=512;
        original_character_size_and_height_unchanged=$true;runtime_tested=$false} | ConvertTo-Json |
        Set-Content -LiteralPath (Join-Path $taskRoot 'build\width_patch_ledger.json') -Encoding utf8
    Write-Output "Built FD managed assembly: $($ledger.Count) literal sites; exact approved advances and history-key alias helpers."
} finally { $module.Dispose() }
