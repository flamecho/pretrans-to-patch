using System;
using System.ComponentModel;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("GARNET CRADLE Portable 简体中文补丁")]
[assembly: AssemblyDescription("选择原盘，在原盘旁生成原文件名_简体中文.iso")]
[assembly: AssemblyVersion("1.2")]
[assembly: AssemblyFileVersion("1.2")]

internal sealed class PatcherForm : Form {
    const string Title = "GARNET CRADLE Portable 简体中文补丁";
    readonly TextBox sourcePath = new TextBox(), targetPath = new TextBox();
    readonly Button browseSource = new Button(), startButton = new Button();
    readonly Label statusText = new Label();
    readonly ProgressBar progressBar = new ProgressBar();
    readonly BackgroundWorker worker = new BackgroundWorker();
    readonly StringBuilder log = new StringBuilder();
    readonly ToolTip hints = new ToolTip();
    string activeTarget;

    internal PatcherForm() {
        Text = Title; Name = "patcherForm";
        Font = new Font("Microsoft YaHei UI", 9F); AutoScaleMode = AutoScaleMode.None;
        FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        var root = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(20), ColumnCount = 1, RowCount = 8 };
        root.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        foreach (float height in new float[] { 36, 48, 42, 42, 58, 22, 60 }) root.RowStyles.Add(new RowStyle(SizeType.Absolute, height));
        root.RowStyles.Add(new RowStyle(SizeType.Percent, 100)); Controls.Add(root);
        root.Controls.Add(new Label { Text = Title, Font = new Font(Font.FontFamily, 14, FontStyle.Bold), Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft }, 0, 0);
        root.Controls.Add(new Label { Text = "选择日版原盘 ULJM05858，生成一个新的汉化 ISO。原版文件会保留。", Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft }, 0, 1);
        sourcePath.Name = "sourcePath"; sourcePath.AccessibleName = "原版 ISO";
        targetPath.Name = "targetPath"; targetPath.AccessibleName = "输出 ISO"; targetPath.ReadOnly = true;
        browseSource.Name = "browseSource"; browseSource.Text = "浏览…";
        root.Controls.Add(PathRow("原版 ISO", sourcePath, browseSource), 0, 2);
        root.Controls.Add(PathRow("输出 ISO", targetPath, null), 0, 3);
        statusText.Name = "statusText"; statusText.Dock = DockStyle.Fill; statusText.TextAlign = ContentAlignment.MiddleLeft; statusText.AutoEllipsis = true;
        root.Controls.Add(statusText, 0, 4);
        progressBar.Name = "progressBar"; progressBar.Dock = DockStyle.Fill; progressBar.Margin = new Padding(0, 2, 0, 3); progressBar.Maximum = 100;
        root.Controls.Add(progressBar, 0, 5);
        var actions = new FlowLayoutPanel { Dock = DockStyle.Fill, FlowDirection = FlowDirection.RightToLeft, Margin = Padding.Empty };
        startButton.Name = "startButton"; startButton.Text = "生成汉化 ISO"; startButton.Size = new Size(150, 34); startButton.Margin = new Padding(0, 15, 0, 0);
        actions.Controls.Add(startButton); root.Controls.Add(actions, 0, 6);
        ClientSize = new Size(770, 410); Shown += delegate { ClientSize = new Size(770, 410); };
        AcceptButton = startButton;
        browseSource.Click += delegate {
            using (var dialog = new OpenFileDialog { Title = "选择未修改的日版 ISO", Filter = "PSP ISO (*.iso)|*.iso", CheckFileExists = true })
                if (dialog.ShowDialog(this) == DialogResult.OK) sourcePath.Text = dialog.FileName;
        };
        sourcePath.TextChanged += delegate {
            try { targetPath.Text = String.IsNullOrWhiteSpace(sourcePath.Text) ? "" : DefaultOutput(sourcePath.Text); }
            catch (Exception) { targetPath.Text = ""; }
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
            progressBar.Value = p.Percent; SetStatus(p.Percent + "%  " + p.Stage + "：" + p.Message);
            if (p.Log) Log(p.Stage + "：" + p.Message);
        };
        worker.RunWorkerCompleted += delegate(object sender, RunWorkerCompletedEventArgs e) {
            SetBusy(false);
            if (e.Error != null) {
                SetStatus("未完成：请按提示检查文件。");
                string message = ErrorMessage(e.Error);
                if (File.Exists(activeTarget + ".partial")) message += "\r\n未完成数据仅保存在 .partial 文件中，不能作为游戏 ISO 使用。";
                Log("失败：" + message); Log(e.Error.ToString());
                string logfile = SaveLog(); if (logfile != null) message += "\r\n处理日志：" + logfile;
                MessageBox.Show(this, message, "未完成", MessageBoxButtons.OK, MessageBoxIcon.Error);
            } else {
                progressBar.Value = 100; SetStatus("已完成：新的汉化 ISO 已生成并校验。");
                Log("输出存在：" + new FileInfo((string)e.Result).Length + " 字节。原版 ISO 已保留。"); SaveLog();
                MessageBox.Show(this, "新的汉化 ISO 已生成并校验：\r\n" + (string)e.Result, "已完成", MessageBoxButtons.OK, MessageBoxIcon.Information);
            }
        };
        FormClosing += delegate(object sender, FormClosingEventArgs e) {
            if (worker.IsBusy) { e.Cancel = true; SetStatus("请等待当前生成和校验完成。"); }
        };
    }
    static Control PathRow(string title, TextBox path, Button button) {
        var row = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 3, Margin = Padding.Empty };
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 84)); row.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100)); row.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 96));
        row.Controls.Add(new Label { Text = title, Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft }, 0, 0);
        path.Dock = DockStyle.Fill; path.Margin = new Padding(0, 8, 8, 0); row.Controls.Add(path, 1, 0);
        if (button != null) { button.Dock = DockStyle.Fill; button.Margin = new Padding(0, 3, 0, 3); row.Controls.Add(button, 2, 0); }
        return row;
    }
    internal static string DefaultOutput(string source) { return Path.Combine(Path.GetDirectoryName(source), Path.GetFileNameWithoutExtension(source) + "_简体中文.iso"); }
    void StartPatch() {
        if (worker.IsBusy) return;
        string source = sourcePath.Text, target = targetPath.Text;
        try { PatchEngine.ValidatePaths(ref source, ref target); }
        catch (Exception e) { SetStatus("未开始：请检查所选文件。"); MessageBox.Show(this, ErrorMessage(e), "请选择文件", MessageBoxButtons.OK, MessageBoxIcon.Warning); return; }
        activeTarget = target; progressBar.Value = 0; log.Length = 0; SetStatus("正在准备……"); SetBusy(true);
        if (!(SynchronizationContext.Current is WindowsFormsSynchronizationContext))
            SynchronizationContext.SetSynchronizationContext(new WindowsFormsSynchronizationContext());
        worker.RunWorkerAsync(new string[] { source, target });
    }
    void SetBusy(bool busy) { sourcePath.ReadOnly = busy; browseSource.Enabled = startButton.Enabled = !busy; }
    void SetStatus(string text) { statusText.Text = text; hints.SetToolTip(statusText, text); }
    void Log(string text) { log.AppendLine("[" + DateTime.Now.ToString("HH:mm:ss") + "] " + text); }
    string SaveLog() {
        try {
            string path = activeTarget + ".log.txt";
            if (File.Exists(path)) path = activeTarget + "." + DateTime.Now.ToString("yyyyMMdd_HHmmss") + "." + Guid.NewGuid().ToString("N").Substring(0, 6) + ".log.txt";
            using (var writer = new StreamWriter(new FileStream(path, FileMode.CreateNew, FileAccess.Write), new UTF8Encoding(true))) writer.Write(log.ToString());
            return path;
        } catch (Exception) { return null; }
    }
    internal static string ErrorMessage(Exception e) {
        if (e is UnauthorizedAccessException) return "没有文件访问权限，请选择可读的原版 ISO 并确认所在文件夹可写。\r\n" + e.Message;
        int code = System.Runtime.InteropServices.Marshal.GetHRForException(e) & 0xffff;
        if (e is IOException && (code == 0x70 || code == 0x27)) return "磁盘空间不足，生成已停止。请释放足够空间后重试。";
        if (e is PathTooLongException) return "文件路径过长，请将原版 ISO 放到较短的路径后重试。";
        return e.Message;
    }
}

internal static class Program {
    [STAThread] static int Main(string[] args) {
        if (args.Length != 0) {
            if ((args.Length != 2 && args.Length != 3) || args[0] != "--apply") { Console.Error.WriteLine("用法：工具.exe --apply 原版.iso [新的汉化.iso]"); return 2; }
            try {
                string target = args.Length == 3 ? args[2] : PatcherForm.DefaultOutput(args[1]);
                PatchEngine.Apply(args[1], target, delegate(PatchEngine.PatchProgress p) { Console.WriteLine(p.Percent + "|" + p.Stage + "|" + p.Message); }, null); return 0;
            } catch (Exception e) { Console.Error.WriteLine("处理失败：" + PatcherForm.ErrorMessage(e)); return 1; }
        }
        Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new PatcherForm()); return 0;
    }
}
