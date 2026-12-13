param([string]$TypePattern = 'font|text|message|dialog|dictionary|word|name', [switch]$WriteMethods)
$ErrorActionPreference = 'Stop'
Add-Type -Path '${PTP_INPUT_9D130D4FEA}'
$taskWork = '${PTP_INPUT_75F2D44652}'
$inspectionDir = Join-Path $taskWork 'managed_inspection'
New-Item -ItemType Directory -Path $inspectionDir -Force | Out-Null
foreach ($assemblyName in @('Assembly-CSharp-firstpass.dll', 'Assembly-CSharp.dll', 'UnityEngine.dll')) {
    $assemblyPath = Join-Path $taskWork "dec\Media\Managed\$assemblyName"
    $module = [dnlib.DotNet.ModuleDefMD]::Load($assemblyPath)
    try {
        $results = foreach ($type in $module.GetTypes()) {
            if ($type.FullName -notmatch $TypePattern) { continue }
            $methods = foreach ($method in $type.Methods) {
                $instructions = if ($WriteMethods -and $method.HasBody) { @($method.Body.Instructions | ForEach-Object { $_.ToString() }) } else { @() }
                [pscustomobject]@{name=$method.Name.String; signature=$method.FullName; token=$method.MDToken.Raw; instructions=$instructions}
            }
            [pscustomobject]@{type=$type.FullName; fields=@($type.Fields | ForEach-Object { $_.FullName }); methods=@($methods)}
        }
        $output = Join-Path $inspectionDir "$assemblyName.json"
        ConvertTo-Json -InputObject @($results) -Depth 20 | Set-Content -LiteralPath $output -Encoding utf8
        Write-Output "$assemblyName : $(@($results).Count) matching types"
    } finally {
        $module.Dispose()
    }
}
