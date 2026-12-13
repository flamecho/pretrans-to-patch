# Dot-source after loading the title's original Assembly-CSharp.dll with dnlib.
# sourceAliasMap direction MUST be Chinese displayed name -> original history key.

function Add-HistoryAliasPatch {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)] [dnlib.DotNet.ModuleDef] $Module,
        [Parameter(Mandatory = $true)] [System.Collections.IDictionary] $sourceAliasMap
    )

    $historyType = @($Module.GetTypes() | Where-Object { $_.FullName -eq 'Scenes.HistoryScene' })
    if ($historyType.Count -ne 1) { throw 'Expected one Scenes.HistoryScene type.' }
    $historyType = $historyType[0]
    $helperName = '__TYB_ZH_ToHistoryLookup'
    if (@($historyType.Methods | Where-Object { $_.Name.String -eq $helperName }).Count -ne 0) {
        throw 'History alias helper already exists; refuse duplicate patch.'
    }
    $targetMethods = @($historyType.Methods | Where-Object {
        $_.FullName -eq 'System.Void Scenes.HistoryScene::SetHistoryParts(SQLite.PreparedStatement,Scenes.HistoryDataParts,System.String,System.String,System.String,System.String,System.UInt32)'
    })
    if ($targetMethods.Count -ne 1) {
        throw 'History method token/signature mismatch; wrong source assembly.'
    }
    $target = $targetMethods[0]
    if (-not $target.HasBody) { throw 'History method has no body.' }

    $pairs = [System.Collections.Generic.List[object]]::new()
    foreach ($aliasKey in @($sourceAliasMap.Keys | Sort-Object)) {
        $aliasName = [string]$aliasKey
        $originalKey = [string]$sourceAliasMap[$aliasKey]
        if ([string]::IsNullOrEmpty($aliasName) -or [string]::IsNullOrEmpty($originalKey)) {
            throw 'History aliases must be non-empty exact strings.'
        }
        if ($aliasName -eq $originalKey) { continue }
        if ($aliasName -in @('%name%', '__heroine__', '__monologue__', '__sceneback__', 'その他') -or
            $originalKey -in @('%name%', '__heroine__', '__monologue__', '__sceneback__', 'その他')) {
            throw 'Do not remap dynamic names or reserved history sentinel keys.'
        }
        $pairs.Add([pscustomobject]@{ alias = $aliasName; original = $originalKey })
    }
    if ($pairs.Count -eq 0) { throw 'No differing history aliases supplied.' }

    $instructions = $target.Body.Instructions
    $compareSites = [System.Collections.Generic.List[object]]::new()
    for ($index = 2; $index -lt $instructions.Count; $index++) {
        $current = $instructions[$index]
        if ($current.OpCode.Code -eq [dnlib.DotNet.Emit.Code]::Callvirt -and
            $null -ne $current.Operand -and
            $current.Operand.FullName -eq 'System.Boolean System.String::Equals(System.String)' -and
            $instructions[$index - 1].OpCode.Code -eq [dnlib.DotNet.Emit.Code]::Ldarg_3 -and
            $instructions[$index - 2].OpCode.Code -eq [dnlib.DotNet.Emit.Code]::Ldloc_3) {
            $compareSites.Add([pscustomobject]@{ Index = $index; Instruction = $current })
        }
    }
    if ($compareSites.Count -ne 1) { throw 'Expected exactly one table-name versus log-name comparator.' }
    $compareSite = $compareSites[0]
    foreach ($instruction in $instructions) {
        if ($instruction.Operand -is [dnlib.DotNet.Emit.Instruction] -and
            [object]::ReferenceEquals($instruction.Operand, $compareSite.Instruction)) {
            throw 'Incoming branch at the comparison requires explicit retargeting; refuse unsafe injection.'
        }
        if ($instruction.Operand -is [dnlib.DotNet.Emit.Instruction[]] -and
            @($instruction.Operand | Where-Object { [object]::ReferenceEquals($_, $compareSite.Instruction) }).Count -ne 0) {
            throw 'Incoming switch at comparison requires explicit retargeting; refuse unsafe injection.'
        }
    }
    # Offset is an additional assertion on a fresh source assembly. If another authorized
    # patch has recomputed offsets, the exact surrounding opcode/operand assertions above
    # still select the intended method-local consumer unambiguously.
    $sourceOffset = [uint32]$compareSite.Instruction.Offset

    $equality = @($Module.GetMemberRefs() | Where-Object {
        $_.FullName -eq 'System.Boolean System.String::op_Equality(System.String,System.String)'
    } | Select-Object -First 1)
    if ($equality.Count -ne 1) { throw 'Source module lacks the expected mscorlib String.op_Equality reference.' }
    $equality = $equality[0]
    $signature = [dnlib.DotNet.MethodSig]::CreateStatic($Module.CorLibTypes.String, $Module.CorLibTypes.String)
    $attributes = [dnlib.DotNet.MethodAttributes](([int][dnlib.DotNet.MethodAttributes]::Private) -bor ([int][dnlib.DotNet.MethodAttributes]::Static) -bor ([int][dnlib.DotNet.MethodAttributes]::HideBySig))
    $implementation = [dnlib.DotNet.MethodImplAttributes](([int][dnlib.DotNet.MethodImplAttributes]::IL) -bor ([int][dnlib.DotNet.MethodImplAttributes]::Managed))
    $helper = [dnlib.DotNet.MethodDefUser]::new($helperName, $signature, $implementation, $attributes)
    $helper.Body = [dnlib.DotNet.Emit.CilBody]::new()
    $helper.Body.InitLocals = $false
    $helper.Body.MaxStack = [uint16]2
    foreach ($pair in $pairs) {
        $next = [dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Nop)
        $helper.Body.Instructions.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldarg_0))
        $helper.Body.Instructions.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldstr, [string]$pair.alias))
        $helper.Body.Instructions.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Call, [dnlib.DotNet.IMethod]$equality))
        $helper.Body.Instructions.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Brfalse, $next))
        $helper.Body.Instructions.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldstr, [string]$pair.original))
        $helper.Body.Instructions.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ret))
        $helper.Body.Instructions.Add($next)
    }
    $helper.Body.Instructions.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ldarg_0))
    $helper.Body.Instructions.Add([dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Ret))
    $historyType.Methods.Add($helper)
    $injectedCall = [dnlib.DotNet.Emit.Instruction]::Create([dnlib.DotNet.Emit.OpCodes]::Call, [dnlib.DotNet.IMethod]$helper)
    $instructions.Insert([int]$compareSite.Index, $injectedCall)
    return [pscustomobject]@{
        method_token = ('0x{0:X8}' -f $target.MDToken.Raw)
        method = $target.FullName
        original_compare_offset = ('0x{0:X4}' -f $sourceOffset)
        original_source_compare_offset = '0x003D'
        helper = $helper.FullName
        source_alias_direction = 'translated_visible_name_to_original_history_key'
        aliases = @($pairs)
        only_lookup_argument_normalized = $true
        display_SetName_argument_unchanged = $true
        history_tables_unchanged = $true
        dynamic_heroine_path_unchanged = $true
    }
}
