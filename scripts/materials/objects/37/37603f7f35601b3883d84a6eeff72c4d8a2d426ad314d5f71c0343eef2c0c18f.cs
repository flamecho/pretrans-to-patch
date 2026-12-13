using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;

internal static class StartChineseGameLauncher
{
    private const uint WmFontChange = 0x001D;
    private const uint SmtoAbortIfHung = 0x0002;
    private const uint MessageBoxError = 0x00000010;
    private const uint MessageBoxInfo = 0x00000040;
    private static bool fontRegistered;
    private static string fontPath;

    [DllImport("gdi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern int AddFontResourceEx(string fileName, uint flags, IntPtr reserved);

    [DllImport("gdi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool RemoveFontResourceEx(string fileName, uint flags, IntPtr reserved);

    [DllImport("user32.dll", CharSet = CharSet.Unicode, EntryPoint = "SendMessageTimeoutW", SetLastError = true)]
    private static extern IntPtr SendMessageTimeout(IntPtr hwnd, uint msg, UIntPtr wParam, IntPtr lParam,
        uint flags, uint timeout, out UIntPtr result);

    [DllImport("user32.dll", CharSet = CharSet.Unicode, EntryPoint = "MessageBoxW")]
    private static extern int MessageBox(IntPtr hwnd, string text, string caption, uint type);

    [STAThread]
    private static int Main(string[] args)
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string gameExe = Path.Combine(root, "grimmDC.exe");
        fontPath = Path.Combine(root, "fonts", "GrimmDC-Chinese", "GrimmDC-SourceHanSansSC-Regular.otf");
        try
        {
            if (!File.Exists(gameExe)) throw new FileNotFoundException("找不到已打补丁的游戏程序。", gameExe);
            if (!File.Exists(fontPath)) throw new FileNotFoundException("找不到随游戏附带的中文字体。", fontPath);

            RegisterLocalFont();
            if (args.Length == 1 && args[0] == "--verify-font")
            {
                UnregisterLocalFont();
                MessageBox(IntPtr.Zero, "随游戏附带的中文字体已成功临时加载并卸载。", "字体检查通过", MessageBoxInfo);
                return 0;
            }

            ProcessStartInfo start = new ProcessStartInfo();
            start.FileName = gameExe;
            start.WorkingDirectory = root;
            start.UseShellExecute = true;
            using (Process game = Process.Start(start))
            {
                if (game == null) throw new InvalidOperationException("无法启动游戏程序。");
                game.WaitForExit();
                return game.ExitCode;
            }
        }
        catch (Exception ex)
        {
            MessageBox(IntPtr.Zero, ex.Message, "启动汉化版失败", MessageBoxError);
            return 1;
        }
        finally
        {
            if (fontRegistered)
            {
                bool removed = RemoveFontResourceEx(fontPath, 0, IntPtr.Zero);
                fontRegistered = false;
                BroadcastFontChange();
                if (!removed)
                    MessageBox(IntPtr.Zero, "游戏已退出，但 Windows 未确认临时字体卸载。", "字体提示", MessageBoxInfo);
            }
        }
    }

    private static void RegisterLocalFont()
    {
        int count = AddFontResourceEx(fontPath, 0, IntPtr.Zero);
        if (count < 1)
            throw new InvalidOperationException("Windows 无法从游戏目录加载中文字体。错误代码：" + Marshal.GetLastWin32Error());
        fontRegistered = true;
        BroadcastFontChange();
    }

    private static void UnregisterLocalFont()
    {
        if (!fontRegistered) return;
        bool removed = RemoveFontResourceEx(fontPath, 0, IntPtr.Zero);
        fontRegistered = false;
        BroadcastFontChange();
        if (!removed) throw new InvalidOperationException("Windows 未确认临时字体卸载。错误代码：" + Marshal.GetLastWin32Error());
    }

    private static void BroadcastFontChange()
    {
        UIntPtr result;
        SendMessageTimeout(new IntPtr(0xffff), WmFontChange, UIntPtr.Zero, IntPtr.Zero,
            SmtoAbortIfHung, 3000, out result);
    }
}
