param([string]$OutputDirectory = (Join-Path $PSScriptRoot 'dist'))
$ErrorActionPreference = 'Stop'
function Get-Sha256([string]$Path) {
    $stream = [IO.File]::OpenRead($Path)
    $hasher = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($hasher.ComputeHash($stream)).Replace('-','').ToLowerInvariant() }
    finally { $hasher.Dispose(); $stream.Dispose() }
}
$payload = Join-Path $PSScriptRoot 'members.gz'
$expected = 'a79dc9bc844cfd929ca6bf770a4325f0b9952aff9f73158b2de00c18e57ea933'
if ((Get-Sha256 $payload) -ne $expected) { throw '内置补丁损坏或不匹配。' }
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (!(Test-Path -LiteralPath $compiler)) { $compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework\v4.0.30319\csc.exe' }
if (!(Test-Path -LiteralPath $compiler)) { throw '找不到 .NET Framework 4 系列 C# 编译器。' }
$OutputDirectory = [IO.Path]::GetFullPath($OutputDirectory)
New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
$exe = Join-Path $OutputDirectory 'GarnetCradle_PSP_CHS_Patcher.exe'
if (Test-Path -LiteralPath $exe) { throw '输出 EXE 已存在，请指定新的构建目录。' }
$arguments = @('/nologo', '/target:winexe', '/platform:anycpu', '/optimize+', '/utf8output', '/codepage:65001',
    '/reference:System.Windows.Forms.dll', '/reference:System.Drawing.dll',
    ('/resource:' + $payload + ',members.gz'), ('/out:' + $exe),
    (Join-Path $PSScriptRoot 'PatchEngine.cs'), (Join-Path $PSScriptRoot 'PatcherReferenceGui.cs'))
& $compiler @arguments
if ($LASTEXITCODE -ne 0) { throw '编译失败。请检查编译错误。' }
if (!(Test-Path -LiteralPath $exe)) { throw '未生成 EXE。' }
[pscustomobject]@{ Path = $exe; SHA256 = (Get-Sha256 $exe) }
