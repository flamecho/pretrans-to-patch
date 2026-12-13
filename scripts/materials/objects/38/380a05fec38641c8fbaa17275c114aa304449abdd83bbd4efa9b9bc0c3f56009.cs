using System;
using System.ComponentModel;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("GARNET CRADLE PSP 简体中文 ISO 合成工具")]
[assembly: AssemblyDescription("中文简洁界面，内部文件校验，保留原始 ISO")]
[assembly: AssemblyVersion("1.2")]
[assembly: AssemblyFileVersion("1.2")]

internal sealed class PatcherForm : Form {
    const string Title = "GARNET CRADLE PSP 简体中文补丁";
    readonly TextBox sourcePath = new TextBox(), targetPath = new TextBox();
    readonly Button browseSource = new Button(), browseTarget = new Button(), startButton = new Button();
    readonly Label statusText = new Label(), percentText = new Label();
    readonly ProgressBar progressBar = new ProgressBar();
    readonly RichTextBox logBox = new RichTextBox();
    readonly LinkLabel logToggle = new LinkLabel();
    readonly TableLayoutPanel root;
    readonly BackgroundWorker worker = new BackgroundWorker();
    readonly ToolTip hints = new ToolTip();
    bool logExpanded;
    string activeTarget;

    internal PatcherForm() {
        Text = Title + " · N2 v1.2"; Name = "patcherForm";
        Font = new Font("Microsoft YaHei UI", 9F); AutoScaleMode = AutoScaleMode.None;
        FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        BackColor = Color.FromArgb(248, 249, 251);
        root = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(20), ColumnCount = 1, RowCount = 8 };
        root.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        foreach (float height in new float[] { 36, 44, 42, 42, 36, 22, 54, 0 })
            root.RowStyles.Add(new RowStyle(SizeType.Absolute, height));
        Controls.Add(root);
        root.Controls.Add(new Label { Text = Title, Font = new Font(Font.FontFamily, 14, FontStyle.Bold), Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft }, 0, 0);
        root.Controls.Add(new Label { Text = "选择日版原盘 ULJM05858，生成一个新的汉化 ISO。原版文件会保留。", Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft, ForeColor = Color.FromArgb(75, 82, 92) }, 0, 1);
        sourcePath.Name = "sourcePath"; sourcePath.AccessibleName = "原版 ISO 路径";
        targetPath.Name = "targetPath"; targetPath.AccessibleName = "输出 ISO 路径";
        browseSource.Name = "browseSource"; browseSource.Text = "浏览…";
        browseTarget.Name = "browseTarget"; browseTarget.Text = "另存为…";
        root.Controls.Add(PathRow("原版 ISO", sourcePath, browseSource), 0, 2);
        root.Controls.Add(PathRow("输出 ISO", targetPath, browseTarget), 0, 3);
        var statusRow = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 2, Margin = Padding.Empty };
        statusRow.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100)); statusRow.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 55));
        statusText.Name = "statusText"; statusText.Text = "请选择原版 ISO 和输出位置。"; statusText.Dock = DockStyle.Fill;
        statusText.TextAlign = ContentAlignment.MiddleLeft; statusText.AutoEllipsis = true;
        percentText.Name = "percentText"; percentText.Text = "0%"; percentText.Dock = DockStyle.Fill; percentText.TextAlign = ContentAlignment.MiddleRight;
        statusRow.Controls.Add(statusText, 0, 0); statusRow.Controls.Add(percentText, 1, 0); root.Controls.Add(statusRow, 0, 4);
        progressBar.Name = "progressBar"; progressBar.Dock = DockStyle.Fill; progressBar.Margin = new Padding(0, 2, 0, 3); progressBar.Maximum = 100;
        root.Controls.Add(progressBar, 0, 5);
        var actions = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 2, Margin = Padding.Empty };
        actions.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100)); actions.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 160));
        logToggle.Name = "logToggle"; logToggle.Text = "查看日志"; logToggle.Dock = DockStyle.Fill; logToggle.TextAlign = ContentAlignment.MiddleLeft; logToggle.LinkBehavior = LinkBehavior.HoverUnderline;
        startButton.Name = "startButton"; startButton.Text = "生成汉化 ISO"; startButton.Dock = DockStyle.Fill; startButton.Margin = new Padding(0, 10, 0, 6);
        actions.Controls.Add(logToggle, 0, 0); actions.Controls.Add(startButton, 1, 0); root.Controls.Add(actions, 0, 6);
        logBox.Name = "logBox"; logBox.AccessibleName = "处理日志"; logBox.Dock = DockStyle.Fill;
        logBox.ReadOnly = true; logBox.BackColor = Color.White; logBox.BorderStyle = BorderStyle.FixedSingle;
        logBox.DetectUrls = false; logBox.WordWrap = false; logBox.Font = new Font(Font.FontFamily, 8.5F);
        logBox.Margin = new Padding(0, 3, 0, 0); logBox.Visible = false; root.Controls.Add(logBox, 0, 7);
        AcceptButton = startButton;
        ClientSize = new Size(770, 316);
        Shown += delegate { ResizeForLog(); };
        logToggle.LinkClicked += delegate { ShowLog(!logExpanded); };
        browseSource.Click += delegate { ChooseSource(); };
        browseTarget.Click += delegate { ChooseTarget(); };
        sourcePath.TextChanged += delegate {
            if (worker.IsBusy || !String.IsNullOrWhiteSpace(targetPath.Text)) return;
            try { if (File.Exists(sourcePath.Text)) targetPath.Text = DefaultOutput(sourcePath.Text); } catch (ArgumentException) { }
        };
        startButton.Click += delegate { StartPatch(); };
        worker.WorkerReportsProgress = true;
        worker.DoWork += delegate(object sender, DoWorkEventArgs e) {
            string[] paths = (string[])e.Argument;
            PatchEngine.Apply(paths[0], paths[1], delegate(PatchEngine.PatchProgress p) { worker.ReportProgress(p.Percent, p); }, null);
            e.Result = paths[1];
        };
        worker.ProgressChanged += delegate(object sender, ProgressChangedEventArgs e) {
            PatchEngine.PatchProgress p = (PatchEngine.PatchProgress)e.UserState;
            progressBar.Value = p.Percent; percentText.Text = p.Percent + "%";
            SetStatus(p.Stage + "：" + p.Message, false);
            if (p.Log) Log(p.Stage + "：" + p.Message);
        };
        worker.RunWorkerCompleted += delegate(object sender, RunWorkerCompletedEventArgs e) {
            SetBusy(false);
            if (e.Error != null) {
                SetStatus("处理失败：" + ErrorMessage(e.Error).Split(new char[] { '\r', '\n' })[0], true);
                Log("失败原因：" + ErrorMessage(e.Error));
                Log(activeTarget != null && File.Exists(activeTarget + ".partial") ? "未完成数据仅保存在 " + activeTarget + ".partial；该文件不是可用 ISO，重试请另选文件名。" : "未生成汉化 ISO。");
                Log("详细信息：" + e.Error.ToString()); ShowLog(true);
            } else {
                progressBar.Value = 100; percentText.Text = "100%";
                SetStatus("已完成：汉化 ISO 已生成并通过校验。", false);
                statusText.ForeColor = Color.FromArgb(20, 110, 50);
                Log("输出：" + (string)e.Result);
                Log("输出存在：" + new FileInfo((string)e.Result).Length + " 字节。原版 ISO 已保留。");
                hints.SetToolTip(statusText, "输出：" + (string)e.Result);
            }
        };
        FormClosing += delegate(object sender, FormClosingEventArgs e) {
            if (worker.IsBusy) { e.Cancel = true; SetStatus("正在生成和校验，请等待处理完成后关闭。", false); }
        };
        Log("已内置本作 N2 补丁。选择原版 ISO 和输出位置后，点击“生成汉化 ISO”。");
    }
    static Control PathRow(string title, TextBox path, Button button) {
        var row = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 3, Margin = Padding.Empty };
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 84)); row.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100)); row.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 96));
        row.Controls.Add(new Label { Text = title, Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft }, 0, 0);
        path.Dock = DockStyle.Fill; path.Margin = new Padding(0, 8, 8, 0); button.Dock = DockStyle.Fill; button.Margin = new Padding(0, 3, 0, 3);
        row.Controls.Add(path, 1, 0); row.Controls.Add(button, 2, 0); return row;
    }
    void ResizeForLog() { ClientSize = new Size(770, logExpanded ? 526 : 316); }
    void ShowLog(bool expanded) { logExpanded = expanded; logBox.Visible = expanded; root.RowStyles[7].Height = expanded ? 210 : 0; logToggle.Text = expanded ? "收起日志" : "查看日志"; ResizeForLog(); }
    static string DefaultOutput(string source) { return Path.Combine(Path.GetDirectoryName(source), Path.GetFileNameWithoutExtension(source) + "_简体中文.iso"); }
    void ChooseSource() {
        using (var dialog = new OpenFileDialog { Title = "选择未修改的日版 ISO", Filter = "PSP ISO (*.iso)|*.iso", CheckFileExists = true })
            if (dialog.ShowDialog(this) == DialogResult.OK) {
                string previous = sourcePath.Text; bool auto = String.IsNullOrWhiteSpace(targetPath.Text);
                try { auto = auto || targetPath.Text == DefaultOutput(previous); } catch (ArgumentException) { }
                sourcePath.Text = dialog.FileName;
                if (auto) targetPath.Text = DefaultOutput(dialog.FileName);
            }
    }
    void ChooseTarget() {
        using (var dialog = new SaveFileDialog { Title = "选择汉化 ISO 输出位置和文件名", Filter = "PSP ISO (*.iso)|*.iso", DefaultExt = "iso", AddExtension = true, OverwritePrompt = false }) {
            try {
                string path = String.IsNullOrWhiteSpace(targetPath.Text) ? (String.IsNullOrWhiteSpace(sourcePath.Text) ? "游戏_简体中文.iso" : DefaultOutput(sourcePath.Text)) : targetPath.Text;
                dialog.FileName = Path.GetFileName(path);
                string folder = Path.GetDirectoryName(path); if (Directory.Exists(folder)) dialog.InitialDirectory = folder;
            } catch (ArgumentException) { dialog.FileName = "游戏_简体中文.iso"; }
            if (dialog.ShowDialog(this) == DialogResult.OK) targetPath.Text = dialog.FileName;
        }
    }
    void StartPatch() {
        if (worker.IsBusy) return;
        string source = sourcePath.Text, target = targetPath.Text;
        try { PatchEngine.ValidatePaths(ref source, ref target); }
        catch (Exception e) { SetStatus("未开始：" + ErrorMessage(e), true); Log(ErrorMessage(e)); ShowLog(true); return; }
        activeTarget = target; progressBar.Value = 0; percentText.Text = "0%";
        SetStatus("正在准备……", false); Log("──────── 开始处理 ────────"); SetBusy(true);
        if (!(SynchronizationContext.Current is WindowsFormsSynchronizationContext))
            SynchronizationContext.SetSynchronizationContext(new WindowsFormsSynchronizationContext());
        worker.RunWorkerAsync(new string[] { source, target });
    }
    void SetBusy(bool busy) { sourcePath.ReadOnly = targetPath.ReadOnly = busy; browseSource.Enabled = browseTarget.Enabled = startButton.Enabled = !busy; }
    void SetStatus(string text, bool error) { statusText.Text = text; statusText.ForeColor = error ? Color.Firebrick : SystemColors.ControlText; hints.SetToolTip(statusText, text); }
    void Log(string message) { logBox.AppendText("[" + DateTime.Now.ToString("HH:mm:ss") + "] " + message + Environment.NewLine); logBox.SelectionStart = logBox.TextLength; if (logExpanded) logBox.ScrollToCaret(); }
    internal static string ErrorMessage(Exception e) {
        if (e is UnauthorizedAccessException) return "没有文件访问权限，请选择可读的原版 ISO 和可写的输出文件夹。\r\n" + e.Message;
        int code = System.Runtime.InteropServices.Marshal.GetHRForException(e) & 0xffff;
        if (e is IOException && (code == 0x70 || code == 0x27)) return "输出磁盘空间不足，生成已停止。请更换输出位置或释放空间。";
        if (e is PathTooLongException) return "文件路径过长，请选择较短的输出路径。";
        return e.Message;
    }
}

internal static class Program {
    [STAThread] static int Main(string[] args) {
        if (args.Length != 0) {
            if (args.Length != 3 || args[0] != "--apply") { Console.Error.WriteLine("用法：工具.exe --apply 原版.iso 新的汉化.iso"); return 2; }
            try { PatchEngine.Apply(args[1], args[2], delegate(PatchEngine.PatchProgress p) { Console.WriteLine(p.Percent + "|" + p.Stage + "|" + p.Message); }, null); return 0; }
            catch (Exception e) { Console.Error.WriteLine("处理失败：" + PatcherForm.ErrorMessage(e)); return 1; }
        }
        Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new PatcherForm()); return 0;
    }
}
