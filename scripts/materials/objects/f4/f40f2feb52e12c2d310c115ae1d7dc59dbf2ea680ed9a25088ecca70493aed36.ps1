$ErrorActionPreference = 'Stop'
Add-Type -Path '${PTP_INPUT_B00EE4CA27}'
$taskRoot = '${PTP_INPUT_40D43A59B6}'
$outputDir = Join-Path $taskRoot 'managed_full'
New-Item -ItemType Directory -Path $outputDir -Force | Out-Null
foreach ($assemblyName in @('Assembly-CSharp.dll','Assembly-CSharp-firstpass.dll')) {
    $module = [dnlib.DotNet.ModuleDefMD]::Load((Join-Path $taskRoot "dec\Media\Managed\$assemblyName"))
    try {
        $types = foreach ($type in $module.GetTypes()) {
            $methods = foreach ($method in $type.Methods) {
                $instructions = if ($method.HasBody) {
                    @($method.Body.Instructions | ForEach-Object {
                        $operand = if ($null -eq $_.Operand) { $null } else { $_.Operand.ToString() }
                        [pscustomobject]@{offset=$_.Offset; op=$_.OpCode.Name; operand=$operand}
                    })
                } else { @() }
                [pscustomobject]@{
                    name=$method.Name.String;signature=$method.FullName;token=$method.MDToken.Raw;
                    locals=if($method.HasBody){@($method.Body.Variables | ForEach-Object{$_.Type.FullName})}else{@()};
                    instructions=$instructions
                }
            }
            [pscustomobject]@{type=$type.FullName;fields=@($type.Fields | ForEach-Object{$_.FullName});methods=@($methods)}
        }
        ConvertTo-Json -InputObject @($types) -Depth 20 -Compress | Set-Content -LiteralPath (Join-Path $outputDir "$assemblyName.json") -Encoding utf8
        Write-Output "$assemblyName : $(@($types).Count) types"
    } finally { $module.Dispose() }
}
