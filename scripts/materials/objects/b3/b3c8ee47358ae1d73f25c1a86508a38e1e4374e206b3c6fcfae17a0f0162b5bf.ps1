param(
    [Parameter(Mandatory=$true)][string]$Exe,
    [Parameter(Mandatory=$true)][string]$Report,
    [ValidateSet('preview','success','failure')][string]$Mode = 'preview',
    [string]$Source = '', [string]$Target = '', [string]$Screenshot = ''
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$Exe = [IO.Path]::GetFullPath($Exe)
$Report = [IO.Path]::GetFullPath($Report)
[System.Windows.Forms.Application]::EnableVisualStyles()
[System.Windows.Forms.Application]::SetCompatibleTextRenderingDefault($false)
$assembly = [Reflection.Assembly]::LoadFile($Exe)
$form = [Activator]::CreateInstance($assembly.GetType('PatcherForm'), $true)
$form.Show()
[System.Windows.Forms.Application]::DoEvents()
function Control([string]$name) { return $form.Controls.Find($name, $true)[0] }
function Snapshot([string]$file) {
    if (!$file) { return }
    $bitmap = New-Object Drawing.Bitmap($form.Width, $form.Height)
    try { $form.DrawToBitmap($bitmap, (New-Object Drawing.Rectangle(0,0,$form.Width,$form.Height))); $bitmap.Save([IO.Path]::GetFullPath($file), [Drawing.Imaging.ImageFormat]::Png) }
    finally { $bitmap.Dispose() }
}
$result = [ordered]@{ installer_sha256 = (Get-FileHash -LiteralPath $Exe -Algorithm SHA256).Hash.ToLowerInvariant(); mode = $Mode; form_visible = $form.Visible; title = $form.Text; screenshot = $Screenshot; game_launched = $false }
$required = @('sourcePath','targetPath','browseSource','browseTarget','startButton','progressBar','statusText','percentText','logToggle')
$controlReport = @()
foreach ($name in $required) {
    $c = Control $name
    if ($null -eq $c -or !$c.Visible) { throw "Missing or invisible GUI control: $name" }
    $r = New-Object Drawing.Rectangle($c.Left,$c.Top,$c.Width,$c.Height)
    if (!$c.Parent.ClientRectangle.Contains($r)) { throw "GUI control outside parent: $name" }
    $controlReport += @{ name=$name; visible=$c.Visible; width=$c.Width; height=$c.Height; text=$c.Text }
}
$result.controls = $controlReport
$result.initial_client_size = @($form.ClientSize.Width,$form.ClientSize.Height)
$result.logs_initially_collapsed = !(Control 'logBox').Visible
if (!$result.logs_initially_collapsed) { throw 'Logs should initially be collapsed.' }
$showLog = $form.GetType().GetMethod('ShowLog', [Reflection.BindingFlags]'Instance,NonPublic')
[void]$showLog.Invoke($form, @($true))
[System.Windows.Forms.Application]::DoEvents()
if (!(Control 'logBox').Visible) { throw 'Log expansion failed.' }
[void]$showLog.Invoke($form, @($false))
[System.Windows.Forms.Application]::DoEvents()
$result.log_toggle_verified = $true
if ($Mode -eq 'preview') { Snapshot $Screenshot }
else {
    (Control 'sourcePath').Text = [IO.Path]::GetFullPath($Source)
    (Control 'targetPath').Text = [IO.Path]::GetFullPath($Target)
    (Control 'startButton').PerformClick()
    [System.Windows.Forms.Application]::DoEvents()
    $result.controls_disabled_during_work = !(Control 'startButton').Enabled -and !(Control 'browseSource').Enabled -and (Control 'sourcePath').ReadOnly
    $watch = [Diagnostics.Stopwatch]::StartNew()
    $heartbeats = 0
    $cancelSent = $false
    while (!(Control 'startButton').Enabled) {
        [System.Windows.Forms.Application]::DoEvents()
        $heartbeats++
        if ($Mode -eq 'cancel' -and (Control 'progressBar').Value -ge 36 -and !$cancelSent) {
            (Control 'cancelButton').PerformClick(); $cancelSent = $true
        }
        if ($watch.Elapsed.TotalSeconds -gt 300) { throw 'GUI processing timeout.' }
        Start-Sleep -Milliseconds 20
    }
    [System.Windows.Forms.Application]::DoEvents()
    $result.heartbeat_count = $heartbeats
    $result.elapsed_seconds = $watch.Elapsed.TotalSeconds
    $result.cancel_clicked = $cancelSent
    $result.percent = (Control 'progressBar').Value
    $result.status = (Control 'statusText').Text
    $result.result = (Control 'statusText').Text
    $result.log = (Control 'logBox').Text
    $result.output_exists = Test-Path -LiteralPath $Target -PathType Leaf
    $result.output_path = [IO.Path]::GetFullPath($Target)
    $result.partial_exists = Test-Path -LiteralPath ($Target + '.partial') -PathType Leaf
    if ($Mode -eq 'success') {
        if (!$result.output_exists -or $result.partial_exists -or $result.percent -ne 100 -or !$result.status.StartsWith('已完成')) { throw 'GUI success state not verified.' }
        if ($heartbeats -lt 20 -or !$result.controls_disabled_during_work) { throw 'Background UI responsiveness not verified.' }
        foreach ($stage in @('核对原版','校验输出')) {
            $matches = [regex]::Matches($result.log, ('\] ' + $stage + '：(\d+)/19'))
            $sequence = @($matches | ForEach-Object { [int]$_.Groups[1].Value })
            if (($sequence -join ',') -ne ((1..19) -join ',')) { throw "Incomplete or unordered GUI log: $stage" }
        }
    } elseif ($Mode -eq 'failure') {
        if ($result.output_exists -or $result.percent -eq 100 -or !$result.status.StartsWith('处理失败')) { throw 'GUI error state not verified.' }
    } else {
        if (!$cancelSent -or $result.output_exists -or !$result.status.StartsWith('已取消')) { throw 'GUI cancellation not verified.' }
    }
    Snapshot $Screenshot
}
$result | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $Report -Encoding UTF8
$form.Close()
$form.Dispose()
Write-Output ($result | ConvertTo-Json -Depth 8)
