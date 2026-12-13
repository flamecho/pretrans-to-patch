using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Windows.Forms;

internal static class AinoutaChineseLauncher
{
    [DllImport("gdi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern int AddFontResource(string fileName);

    [DllImport("gdi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern bool RemoveFontResource(string fileName);

    [STAThread]
    private static int Main()
    {
        string directory = AppDomain.CurrentDomain.BaseDirectory;
        string gamePath = Path.Combine(directory, "MyGame.exe");
        string fontPath = Path.Combine(directory, "AinoutaCNSC.ttf");

        try
        {
            if (!File.Exists(gamePath))
            {
                throw new FileNotFoundException("请将启动器放在 MyGame.exe 所在的游戏目录。", gamePath);
            }

            if (!File.Exists(fontPath))
            {
                throw new FileNotFoundException("没有找到补丁字库 AinoutaCNSC.ttf。", fontPath);
            }

            if (AddFontResource(fontPath) == 0)
            {
                throw new Win32Exception(Marshal.GetLastWin32Error(), "补丁字库加载失败。");
            }

            try
            {
                ProcessStartInfo startInfo = new ProcessStartInfo();
                startInfo.FileName = gamePath;
                startInfo.WorkingDirectory = directory;
                startInfo.UseShellExecute = false;

                using (Process game = Process.Start(startInfo))
                {
                    if (game == null)
                    {
                        throw new InvalidOperationException("无法启动游戏进程。");
                    }

                    game.WaitForExit();
                    return game.ExitCode;
                }
            }
            finally
            {
                RemoveFontResource(fontPath);
            }
        }
        catch (Exception exception)
        {
            MessageBox.Show(
                exception.Message,
                "简体中文启动器",
                MessageBoxButtons.OK,
                MessageBoxIcon.Error);
            return 1;
        }
    }
}
