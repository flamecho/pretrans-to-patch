param([string]$Exe,[string]$Report,[string]$Screenshot='', [ValidateSet('preview','success','failure')][string]$Mode='preview',[string]$Source='')
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type @'
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;
public static class PatcherDialogs {
    public static readonly List<string> Messages=new List<string>();
    static System.Threading.Timer timer;
    public static void Start(){timer=new System.Threading.Timer(delegate(object unused){Dismiss();},null,100,100);}
    public static void Stop(){if(timer!=null)timer.Dispose();}
    delegate bool Callback(IntPtr h,IntPtr p);
    [DllImport("user32.dll")] static extern bool EnumWindows(Callback cb,IntPtr p);
    [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr h,Callback cb,IntPtr p);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h,out uint p);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h,StringBuilder b,int n);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr h,StringBuilder b,int n);
    [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h,uint m,IntPtr w,IntPtr l);
    public static void Dismiss() {
        EnumWindows(delegate(IntPtr h,IntPtr p) {
            uint owner;GetWindowThreadProcessId(h,out owner);if(owner!=(uint)Process.GetCurrentProcess().Id)return true;
            StringBuilder cls=new StringBuilder(128);GetClassName(h,cls,128);if(cls.ToString()!="#32770")return true;
            StringBuilder title=new StringBuilder(256);GetWindowText(h,title,256);
            string name=title.ToString();
            if(name!="已完成"&&name!="未完成"&&name!="请选择文件")return true;
            StringBuilder text=new StringBuilder(name+"\n");
            EnumChildWindows(h,delegate(IntPtr c,IntPtr unused){StringBuilder b=new StringBuilder(8192);GetWindowText(c,b,8192);if(b.Length>0)text.AppendLine(b.ToString());return true;},IntPtr.Zero);
            Messages.Add(text.ToString());PostMessage(h,0x111,new IntPtr(1),IntPtr.Zero);return true;
        },IntPtr.Zero);
    }
}
'@
[System.Windows.Forms.Application]::EnableVisualStyles()
[System.Windows.Forms.Application]::SetCompatibleTextRenderingDefault($false)
$assembly=[Reflection.Assembly]::LoadFile([IO.Path]::GetFullPath($Exe))
$form=[Activator]::CreateInstance($assembly.GetType('PatcherForm'),$true)
$form.Show(); [Windows.Forms.Application]::DoEvents()
function Control([string]$name) { return $form.Controls.Find($name,$true)[0] }
$required=@('sourcePath','targetPath','browseSource','startButton','statusText','progressBar')
foreach($name in $required) {
    $c=Control $name
    if($null -eq $c -or !$c.Visible) { throw "Missing visible control: $name" }
    if(!$c.Parent.ClientRectangle.Contains((New-Object Drawing.Rectangle($c.Left,$c.Top,$c.Width,$c.Height)))) { throw "Clipped control: $name" }
}
$buttons=New-Object Collections.Generic.List[string]
function Buttons($container) { foreach($c in $container.Controls) {if($c -is [Windows.Forms.Button]) {$buttons.Add($c.Text)}; Buttons $c} }
Buttons $form
if($buttons.Count -ne 2) {throw 'Reference layout must have exactly two buttons.'}
if(!(Control 'targetPath').ReadOnly) {throw 'Reference output path must be automatic and readonly.'}
if($form.Text.Contains('v1.') -or $form.Text.Contains('N2')) {throw 'Version must not be in window title.'}
$result=[ordered]@{installer_sha256=(Get-FileHash -LiteralPath $Exe -Algorithm SHA256).Hash.ToLowerInvariant();mode=$Mode;title=$form.Text;client_size=@($form.ClientSize.Width,$form.ClientSize.Height);buttons=$buttons.ToArray();readonly_automatic_output=$true;no_version_in_title=$true;no_extra_controls=$true;game_launched=$false}
$observer=$null
$dialogReport=[IO.Path]::GetFullPath($Report)+'.dialog.json'
try {
    if($Mode -ne 'preview') {
        $Source=[IO.Path]::GetFullPath($Source)
        (Control 'sourcePath').Text=$Source
        $expected=Join-Path ([IO.Path]::GetDirectoryName($Source)) ([IO.Path]::GetFileNameWithoutExtension($Source)+'_简体中文.iso')
        if((Control 'targetPath').Text -ne $expected) {throw 'Automatic output name mismatch.'}
        $helper=Join-Path (Split-Path -Parent ([IO.Path]::GetFullPath($Exe))) 'DialogWatch.exe'
        $observer=Start-Process -FilePath $helper -ArgumentList @([string]$PID,('"'+$dialogReport+'"')) -PassThru -WindowStyle Hidden
        (Control 'startButton').PerformClick()
        $result.controls_disabled_during_work=!(Control 'startButton').Enabled -and !(Control 'browseSource').Enabled -and (Control 'sourcePath').ReadOnly
        $clock=[Diagnostics.Stopwatch]::StartNew();$beats=0
        while(!(Control 'startButton').Enabled -or !(Test-Path -LiteralPath $dialogReport)) {
            [Windows.Forms.Application]::DoEvents();$beats++
            if($clock.Elapsed.TotalSeconds -gt 300) {throw 'GUI processing timeout.'}
            Start-Sleep -Milliseconds 15
        }
        $result.heartbeat_count=$beats;$result.output_path=$expected
        $result.status=(Control 'statusText').Text;$result.percent=(Control 'progressBar').Value
        $dialog=Get-Content -LiteralPath $dialogReport -Raw -Encoding UTF8|ConvertFrom-Json
        $result.dialogs=@($dialog.title)+@($dialog.messages)
        $result.only_own_test_dialog_inspected=$dialog.only_requested_PID_inspected
        $result.output_exists=Test-Path -LiteralPath $expected -PathType Leaf
        $result.partial_exists=Test-Path -LiteralPath ($expected+'.partial') -PathType Leaf
        $result.log_exists=Test-Path -LiteralPath ($expected+'.log.txt') -PathType Leaf
        if(!$result.log_exists) {throw 'Processing log not written.'}
        $result.log=Get-Content -LiteralPath ($expected+'.log.txt') -Raw -Encoding UTF8
        if($Mode -eq 'success') {
            if(!$result.output_exists -or $result.partial_exists -or $result.percent -ne 100 -or !$result.status.StartsWith('已完成')) {throw 'GUI success not verified.'}
            foreach($stage in @('核对原版','校验输出')) {
                $sequence=@([regex]::Matches($result.log,('\] '+$stage+'：(\d+)/19')) | ForEach-Object {[int]$_.Groups[1].Value})
                if(($sequence -join ',') -ne ((1..19)-join ',')) {throw "Incomplete/out-of-order log: $stage"}
            }
        } elseif($result.output_exists -or $result.partial_exists -or $result.percent -eq 100 -or !$result.status.StartsWith('未完成') -or !($result.dialogs -join '').Contains('PARAM.SFO')) {throw 'Concrete GUI mismatch error not verified.'}
    }
    if($Screenshot) {
        $bitmap=New-Object Drawing.Bitmap($form.Width,$form.Height)
        try {$form.DrawToBitmap($bitmap,(New-Object Drawing.Rectangle(0,0,$form.Width,$form.Height)));$bitmap.Save([IO.Path]::GetFullPath($Screenshot),[Drawing.Imaging.ImageFormat]::Png)} finally {$bitmap.Dispose()}
    }
    $result|ConvertTo-Json -Depth 8|Set-Content -LiteralPath $Report -Encoding UTF8
    $result|ConvertTo-Json -Depth 8
} finally {if($observer){$observer.Dispose()};$form.Close();$form.Dispose()}
