param(
    [string]$Toolchain = '',
    [string]$PatchPath = '',
    [string]$OutputDirectory = (Join-Path $PSScriptRoot 'build'),
    [string]$EmbeddedExe = (Join-Path (Split-Path $PSScriptRoot -Parent) 'Jewelic_Nightmare_SC_Patcher.exe')
)
$ErrorActionPreference = 'Stop'
function Get-LiteralSha256([string]$LiteralFile) {
    $stream = [IO.File]::OpenRead($LiteralFile)
    $hasher = [Security.Cryptography.SHA256]::Create()
    try {
        return [BitConverter]::ToString($hasher.ComputeHash($stream)).Replace('-', '').ToLowerInvariant()
    } finally { $hasher.Dispose(); $stream.Dispose() }
}
$expectedPatchHash = '9c5a7580b69aa41acb5b87f313173971c2a96a9650e6a4607f8567261dedd458'
if (-not $Toolchain) {
    $gccCommand = Get-Command 'gcc.exe' -ErrorAction SilentlyContinue
    if (-not $gccCommand) { throw '请用 -Toolchain 指定含 gcc.exe 和 windres.exe 的 w64devkit/MinGW-w64 bin 文件夹。' }
    $Toolchain = Split-Path $gccCommand.Source -Parent
}
$gccPath = Join-Path $Toolchain 'gcc.exe'
$windresPath = Join-Path $Toolchain 'windres.exe'
foreach ($inputFile in @($gccPath, $windresPath)) {
    if (-not (Test-Path -LiteralPath $inputFile -PathType Leaf)) { throw "缺少构建工具：$inputFile" }
}
New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
$OutputDirectory = (Resolve-Path -LiteralPath $OutputDirectory).Path
$exePath = Join-Path $OutputDirectory 'Jewelic_Nightmare_SC_Patcher.exe'
if (Test-Path -LiteralPath $exePath) { throw "为保护已有文件，请选择新的 -OutputDirectory：$exePath" }
if (-not $PatchPath) {
    if (-not (Test-Path -LiteralPath $EmbeddedExe -PathType Leaf)) { throw '未找到已发布 EXE。请用 -PatchPath 提供v1.4.0 的 file_payload.jnfiles（与旧 .jndelta 不通用）。' }
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class JnResourceReader {
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)] public static extern IntPtr LoadLibraryEx(string path, IntPtr reserved, uint flags);
    [DllImport("kernel32.dll", SetLastError=true)] public static extern IntPtr FindResource(IntPtr module, IntPtr name, IntPtr type);
    [DllImport("kernel32.dll", SetLastError=true)] public static extern IntPtr LoadResource(IntPtr module, IntPtr resource);
    [DllImport("kernel32.dll")] public static extern IntPtr LockResource(IntPtr resource);
    [DllImport("kernel32.dll")] public static extern uint SizeofResource(IntPtr module, IntPtr resource);
    [DllImport("kernel32.dll")] public static extern bool FreeLibrary(IntPtr module);
}
'@
    $module = [JnResourceReader]::LoadLibraryEx((Resolve-Path -LiteralPath $EmbeddedExe).Path, [IntPtr]::Zero, 2)
    if ($module -eq [IntPtr]::Zero) { throw '无法以只读资源方式打开已发布 EXE。' }
    try {
        $resource = [JnResourceReader]::FindResource($module, [IntPtr]101, [IntPtr]10)
        $length = [JnResourceReader]::SizeofResource($module, $resource)
        if ($length -ne 130972720) { throw 'EXE 内嵌差分不存在或长度不符。' }
        $pointer = [JnResourceReader]::LockResource([JnResourceReader]::LoadResource($module, $resource))
        if ($pointer -eq [IntPtr]::Zero) { throw '无法读取内嵌差分。' }
        $data = New-Object byte[] $length
        [Runtime.InteropServices.Marshal]::Copy($pointer, $data, 0, $length)
        $PatchPath = Join-Path $OutputDirectory 'embedded_patch.jnfiles'
        if (Test-Path -LiteralPath $PatchPath) { throw '构建目录已有 embedded_patch.jnfiles，请选择新目录。' }
        [IO.File]::WriteAllBytes($PatchPath, $data)
    } finally { [JnResourceReader]::FreeLibrary($module) | Out-Null }
}
$PatchPath = (Resolve-Path -LiteralPath $PatchPath).Path
if ((Get-LiteralSha256 $PatchPath) -ne $expectedPatchHash) { throw '差分 SHA-256 不符：拒绝构建。' }
$localPatch = Join-Path $OutputDirectory 'embedded_patch.jnfiles'
if ($PatchPath -ne $localPatch) { Copy-Item -LiteralPath $PatchPath -Destination $localPatch }
foreach ($sourceFile in @('gui_main.c', 'patch_core.c', 'patch_core.h', 'file_manifest.h', 'iso_core.inc', 'app.manifest')) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $sourceFile) -Destination (Join-Path $OutputDirectory $sourceFile)
}
$template = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'app.rc.in'), [Text.Encoding]::UTF8)
# Relative ASCII filenames also work when the extracted bundle lives in a Chinese path.
$resourceText = $template.Replace('@PATCH@', 'embedded_patch.jnfiles').Replace('@MANIFEST@', 'app.manifest')
$rcPath = Join-Path $OutputDirectory 'app.rc'
[IO.File]::WriteAllText($rcPath, $resourceText, (New-Object Text.UTF8Encoding $false))
$originalPath = $env:PATH
Push-Location -LiteralPath $OutputDirectory
try {
    $env:PATH = $Toolchain + ';' + $env:PATH
    & $windresPath '--codepage=65001' '-i' 'app.rc' '-o' 'app.o' '-O' 'coff'
    if ($LASTEXITCODE -ne 0) { throw '资源编译失败。' }
    & $gccPath '-O2' '-Wall' '-Wextra' '-Werror' '-municode' '-mwindows' '-finput-charset=UTF-8' '-static' '-static-libgcc' '-Wl,--nxcompat,--dynamicbase' 'gui_main.c' 'patch_core.c' 'app.o' '-o' 'Jewelic_Nightmare_SC_Patcher.exe' '-lbcrypt' '-lcomdlg32' '-lcomctl32' '-lshell32' '-lgdi32'
    if ($LASTEXITCODE -ne 0) { throw 'EXE 编译失败。' }
} finally { $env:PATH = $originalPath; Pop-Location }
Write-Output ('SHA-256: ' + (Get-LiteralSha256 $exePath))
Write-Output "构建完成：$exePath"
