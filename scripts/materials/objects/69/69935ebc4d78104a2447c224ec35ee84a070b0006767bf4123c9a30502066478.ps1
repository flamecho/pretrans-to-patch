param([string]$Work, [string]$Out)
$ErrorActionPreference = 'Stop'
$garbro = '${PTP_INPUT_F3C193C2E3}'
Set-Location -LiteralPath $garbro
Add-Type -Path (Join-Path $garbro 'GameRes.dll')
$results = @()
foreach ($version in @('install_base','install_update11')) {
    foreach ($carrier in @('Script.bin','Script2.bin')) {
        $path = Join-Path $Work "$version\app\kamisama1\$carrier"
        $arc = [GameRes.ArcFile]::TryOpen($path)
        if ($null -eq $arc) { throw "GARbro could not open selected carrier" }
        try {
            foreach ($entry in $arc.Dir) {
                if ($entry.Name -match '[\\/:]' -or $entry.Name -in @('.','..')) { throw 'Unsafe test member' }
                $directory = Join-Path $Out "$version\$carrier"
                [void][IO.Directory]::CreateDirectory($directory)
                $destination = Join-Path $directory $entry.Name
                $inputStream = $arc.OpenEntry($entry)
                $outputStream = [IO.File]::Open($destination,[IO.FileMode]::CreateNew)
                try { $inputStream.CopyTo($outputStream) } finally { $inputStream.Dispose(); $outputStream.Dispose() }
                $hash=(Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash.ToLowerInvariant()
                $results += [pscustomobject]@{selector="$version/$carrier/$($entry.Name)";bytes=(Get-Item -LiteralPath $destination).Length;sha256=$hash}
            }
        } finally { $arc.Dispose() }
    }
}
$system = [GameRes.ArcFile]::TryOpen((Join-Path $Work 'full_base_install\app\kamisama1\System.bin'))
try {
    $entry = $system.Dir | Where-Object { $_.Name -ieq 'Settings2.xml' }
    if ($null -eq $entry) { throw 'Active settings member absent' }
    $sourceStream = $system.OpenEntry($entry)
    $destination = Join-Path $Out 'Settings2.xml'
    $targetStream = [IO.File]::Open($destination,[IO.FileMode]::CreateNew)
    try { $sourceStream.CopyTo($targetStream) } finally { $sourceStream.Dispose(); $targetStream.Dispose() }
    $results += [pscustomobject]@{selector='System.bin/Settings2.xml';bytes=(Get-Item -LiteralPath $destination).Length;sha256=(Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash.ToLowerInvariant()}
} finally { $system.Dispose() }
$json=ConvertTo-Json -InputObject @($results) -Depth 5
[IO.File]::WriteAllText((Join-Path $Out 'independent_manifest.json'),$json,[Text.UTF8Encoding]::new($false))
Write-Output "GARbro exported $($results.Count) independently decoded members."
