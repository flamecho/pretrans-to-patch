using System;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("GARNET CRADLE PSP 简体中文 ISO 合成工具")]
[assembly: AssemblyDescription("中文窗口，内部游戏文件校验，保留原始 ISO")]
[assembly: AssemblyVersion("1.2.0.0")]
[assembly: AssemblyFileVersion("1.2.0.0")]

internal sealed class PatcherForm : Form {
    const string Title = "GARNET CRADLE PSP 简体中文补丁";
    readonly TextBox sourcePath = new TextBox(), targetPath = new TextBox();
    readonly Button browseSource = new Button(), browseTarget = new Button();
    readonly Button startButton = new Button(), cancelButton = new Button(), saveLogButton = new Button();
    readonly Label statusText = new Label(), percentText = new Label();
    readonly ProgressBar progressBar = new ProgressBar();
    readonly RichTextBox logBox = new RichTextBox();
    readonly TextBox resultText = new TextBox();
    readonly BackgroundWorker worker = new BackgroundWorker();
    volatile bool cancelRequested;
    string activeTarget;

    internal PatcherForm() {
        Text = Title + " · N2 v1.2"; Name = "patcherForm";
        AutoScaleMode = AutoScaleMode.None;
        Font = new Font("Microsoft YaHei UI", 9F);
        ClientSize = new Size(800, 590); MinimumSize = new Size(816, 629);
        StartPosition = FormStartPosition.CenterScreen;
        BackColor = Color.FromArgb(248, 249, 251);
        var root = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(20), ColumnCount = 1, RowCount = 11 };
        root.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        foreach (float height in new float[] { 38, 42, 42, 42, 33, 25, 30, 0, 65, 48, 20 })
            root.RowStyles.Add(height == 0 ? new RowStyle(SizeType.Percent, 100) : new RowStyle(SizeType.Absolute, height));
        Controls.Add(root);
        var heading = new Label { Text = Title, Font = new Font(Font.FontFamily, 15, FontStyle.Bold), Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft };
        root.Controls.Add(heading, 0, 0);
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
        root.Controls.Add(new Label { Text = "处理日志", Dock = DockStyle.Fill, TextAlign = ContentAlignment.BottomLeft, ForeColor = Color.FromArgb(75, 82, 92) }, 0, 6);
        logBox.Name = "logBox"; logBox.AccessibleName = "处理日志"; logBox.Dock = DockStyle.Fill;
        logBox.ReadOnly = true; logBox.BackColor = Color.White; logBox.BorderStyle = BorderStyle.FixedSingle;
        logBox.DetectUrls = false; logBox.WordWrap = false; logBox.Font = new Font(Font.FontFamily, 8.5F);
        logBox.Margin = new Padding(0, 5, 0, 5); root.Controls.Add(logBox, 0, 7);
        resultText.Name = "resultText"; resultText.AccessibleName = "处理结果"; resultText.Dock = DockStyle.Fill;
        resultText.Multiline = true; resultText.ReadOnly = true; resultText.BorderStyle = BorderStyle.None;
        resultText.BackColor = BackColor; resultText.ScrollBars = ScrollBars.Vertical;
        resultText.Text = "已内置 N2 汉化补丁，无需另选补丁文件。支持内部游戏文件一致、盘面布局不同的 ISO。";
        root.Controls.Add(resultText, 0, 8);
        var actions = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 4, Margin = Padding.Empty };
        actions.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 102)); actions.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        actions.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 100)); actions.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 150));
        saveLogButton.Name = "saveLogButton"; saveLogButton.Text = "保存日志…"; saveLogButton.Dock = DockStyle.Fill;
        cancelButton.Name = "cancelButton"; cancelButton.Text = "取消处理"; cancelButton.Enabled = false; cancelButton.Dock = DockStyle.Fill;
        startButton.Name = "startButton"; startButton.Text = "生成汉化 ISO"; startButton.Dock = DockStyle.Fill;
        actions.Controls.Add(saveLogButton, 0, 0); actions.Controls.Add(cancelButton, 2, 0); actions.Controls.Add(startButton, 3, 0);
        root.Controls.Add(actions, 0, 9);
        root.Controls.Add(new Label { Text = "N2 v1.2  ·  仅支持本作 PSP 日版 / APP_VER 01.00", Dock = DockStyle.Fill, ForeColor = Color.DimGray, TextAlign = ContentAlignment.BottomLeft }, 0, 10);
        AcceptButton = startButton;
        browseSource.Click += delegate { ChooseSource(); };
        browseTarget.Click += delegate { ChooseTarget(); };
        sourcePath.TextChanged += delegate {
            if (worker.IsBusy || !String.IsNullOrWhiteSpace(targetPath.Text)) return;
            try { if (File.Exists(sourcePath.Text)) targetPath.Text = DefaultOutput(sourcePath.Text); } catch (ArgumentException) { }
        };
        startButton.Click += delegate { StartPatch(); };
        cancelButton.Click += delegate { RequestCancel(); };
        saveLogButton.Click += delegate { SaveLog(); };
        worker.WorkerReportsProgress = true;
        worker.DoWork += delegate(object sender, DoWorkEventArgs e) {
            string[] paths = (string[])e.Argument;
            try {
                PatchEngine.Apply(paths[0], paths[1], delegate(PatchEngine.PatchProgress p) { worker.ReportProgress(p.Percent, p); }, delegate { return cancelRequested; });
                e.Result = paths[1];
            } catch (OperationCanceledException) { e.Cancel = true; }
        };
        worker.ProgressChanged += delegate(object sender, ProgressChangedEventArgs e) {
            PatchEngine.PatchProgress p = (PatchEngine.PatchProgress)e.UserState;
            progressBar.Value = p.Percent; percentText.Text = p.Percent + "%";
            statusText.Text = p.Stage + "：" + p.Message;
            if (p.Log) Log(p.Stage + "：" + p.Message);
        };
        worker.RunWorkerCompleted += delegate(object sender, RunWorkerCompletedEventArgs e) {
            SetBusy(false);
            if (e.Cancelled) {
                statusText.Text = "已取消，未生成最终 ISO。";
                resultText.ForeColor = Color.FromArgb(140, 80, 0); resultText.Text = statusText.Text + PartialNotice();
                Log(resultText.Text);
            } else if (e.Error != null) {
                statusText.Text = "处理失败，请查看原因。";
                resultText.ForeColor = Color.Firebrick;
                resultText.Text = ErrorMessage(e.Error) + PartialNotice();
                Log("失败：" + resultText.Text); Log("详细信息：" + e.Error.ToString());
            } else {
                progressBar.Value = 100; percentText.Text = "100%";
                statusText.Text = "已完成：汉化 ISO 已生成并通过全部内部文件核验。";
                resultText.ForeColor = Color.FromArgb(20, 110, 50);
                resultText.Text = "成功生成：" + (string)e.Result + "\r\n原版 ISO 已保留。";
                Log("输出存在：" + new FileInfo((string)e.Result).Length + " 字节；处理完成。");
            }
        };
        FormClosing += delegate(object sender, FormClosingEventArgs e) { if (worker.IsBusy) { e.Cancel = true; RequestCancel(); } };
        Log("已就绪。先选择原版 ISO，再选择输出位置，点击“生成汉化 ISO”。");
    }
    static Control PathRow(string title, TextBox path, Button button) {
        var row = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 3, Margin = Padding.Empty };
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 84)); row.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100)); row.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 96));
        row.Controls.Add(new Label { Text = title, Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft }, 0, 0);
        path.Dock = DockStyle.Fill; path.Margin = new Padding(0, 8, 8, 0); button.Dock = DockStyle.Fill; button.Margin = new Padding(0, 3, 0, 3);
        row.Controls.Add(path, 1, 0); row.Controls.Add(button, 2, 0); return row;
    }
    static string DefaultOutput(string source) { return Path.Combine(Path.GetDirectoryName(source), Path.GetFileNameWithoutExtension(source) + "_简体中文.iso"); }
    void ChooseSource() {
        using (var dialog = new OpenFileDialog { Title = "选择未修改的日版 ISO", Filter = "PSP ISO (*.iso)|*.iso", CheckFileExists = true })
            if (dialog.ShowDialog(this) == DialogResult.OK) {
                string previous = sourcePath.Text;
                bool auto = String.IsNullOrWhiteSpace(targetPath.Text);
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
        catch (Exception e) { statusText.Text = "未开始：请检查所选文件。"; resultText.ForeColor = Color.Firebrick; resultText.Text = ErrorMessage(e); Log(resultText.Text); return; }
        activeTarget = target; cancelRequested = false;
        progressBar.Value = 0; percentText.Text = "0%"; resultText.ForeColor = Color.FromArgb(60, 65, 75);
        resultText.Text = "正在处理。完整核验通过后才生成最终 ISO。"; statusText.Text = "正在准备……";
        Log("──────── 开始新的处理 ────────"); SetBusy(true);
        if (!(SynchronizationContext.Current is WindowsFormsSynchronizationContext))
            SynchronizationContext.SetSynchronizationContext(new WindowsFormsSynchronizationContext());
        worker.RunWorkerAsync(new string[] { source, target });
    }
    void SetBusy(bool busy) { sourcePath.ReadOnly = targetPath.ReadOnly = busy; browseSource.Enabled = browseTarget.Enabled = startButton.Enabled = !busy; cancelButton.Enabled = busy; }
    void RequestCancel() { if (!worker.IsBusy) return; cancelRequested = true; cancelButton.Enabled = false; statusText.Text = "正在安全停止，请等待当前文件操作结束……"; }
    string PartialNotice() { return activeTarget != null && File.Exists(activeTarget + ".partial") ? "\r\n未完成数据保留在：" + activeTarget + ".partial\r\n该文件不是可用 ISO；重试请另选文件名。" : "\r\n本次未生成新的汉化 ISO。"; }
    void Log(string message) { logBox.AppendText("[" + DateTime.Now.ToString("HH:mm:ss") + "] " + message + Environment.NewLine); logBox.SelectionStart = logBox.TextLength; logBox.ScrollToCaret(); }
    void SaveLog() {
        using (var dialog = new SaveFileDialog { Title = "保存处理日志", Filter = "文本日志 (*.txt)|*.txt", FileName = "GarnetCradle_处理日志_" + DateTime.Now.ToString("yyyyMMdd_HHmmss") + ".txt" }) {
            if (dialog.ShowDialog(this) != DialogResult.OK) return;
            try { using (var writer = new StreamWriter(new FileStream(dialog.FileName, FileMode.CreateNew, FileAccess.Write), new UTF8Encoding(true))) writer.Write(logBox.Text); Log("日志已保存：" + dialog.FileName); }
            catch (Exception e) { resultText.ForeColor = Color.Firebrick; resultText.Text = "日志保存失败：" + e.Message; }
        }
    }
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
