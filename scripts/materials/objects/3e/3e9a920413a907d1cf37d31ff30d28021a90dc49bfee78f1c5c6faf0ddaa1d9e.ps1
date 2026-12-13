param([string]$Work, [string]$Out)
$ErrorActionPreference = 'Stop'
$garbro = '${PTP_INPUT_9153300D5E}'
Set-Location -LiteralPath $garbro
Add-Type -Path (Join-Path $garbro 'GameRes.dll')
$results = @()
foreach ($version in @('install_base','install_update11')) {
    $path = Join-Path $Work "$version\app\kamisama1\Script.bin"
    $arc = [GameRes.ArcFile]::TryOpen($path)
    if ($null -eq $arc) { throw 'GARbro cannot open Script.bin' }
    try {
        foreach ($entry in $arc.Dir) {
            if ($entry.Name -match '[\\/:]' -or $entry.Name -in @('.','..')) { throw 'Unsafe member path' }
            $directory = Join-Path $Out "$version\Script.bin"
            [void][IO.Directory]::CreateDirectory($directory)
            $destination = Join-Path $directory $entry.Name
            $inputStream = $arc.OpenEntry($entry)
            $outputStream = [IO.File]::Open($destination,[IO.FileMode]::CreateNew)
            try { $inputStream.CopyTo($outputStream) } finally { $inputStream.Dispose(); $outputStream.Dispose() }
            $results += [pscustomobject]@{selector="$version/Script.bin/$($entry.Name)";bytes=(Get-Item -LiteralPath $destination).Length;sha256=(Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash.ToLowerInvariant()}
        }
    } finally { $arc.Dispose() }
}
$system = [GameRes.ArcFile]::TryOpen((Join-Path $Work 'install_base\app\kamisama1\System.bin'))
if ($null -eq $system) { throw 'GARbro cannot open System.bin' }
try {
    $entry = $system.Dir | Where-Object { $_.Name -ieq 'Settings.xml' }
    if ($null -eq $entry) { throw 'Active settings absent' }
    $sourceStream = $system.OpenEntry($entry)
    $destination = Join-Path $Out 'Settings.xml'
    $targetStream = [IO.File]::Open($destination,[IO.FileMode]::CreateNew)
    try { $sourceStream.CopyTo($targetStream) } finally { $sourceStream.Dispose(); $targetStream.Dispose() }
    $results += [pscustomobject]@{selector='System.bin/Settings.xml';bytes=(Get-Item -LiteralPath $destination).Length;sha256=(Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash.ToLowerInvariant()}
} finally { $system.Dispose() }
[IO.File]::WriteAllText((Join-Path $Out 'independent_manifest.json'),(ConvertTo-Json -InputObject @($results) -Depth 5),[Text.UTF8Encoding]::new($false))
Write-Output "GARbro exported $($results.Count) independent members."
