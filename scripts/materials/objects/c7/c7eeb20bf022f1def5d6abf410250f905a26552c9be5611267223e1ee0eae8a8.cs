// Self-contained Windows delta applicator. Requires the user's exact retail ISO.
// No game launch, network connection, key material, or in-place modification.
using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Windows.Forms;
using System.Drawing;

internal static class IsoPatch {
    const long SourceSize = 1192558592L;
    const long TargetSize = 1205166080L;
    const string SourceHash = "def395e59bb6794ffa923033b65870d322ad4483fd1471b26313c5a5351f38c2";
    const string TargetHash = "27860f3ae058fc6f6ff226ed7a5f45bdf1b9f02e0e13829fcb16cfe6fdc19306";
    const string Caption = "GARNET CRADLE PSP 简体中文补丁 N2 v1.0";

    static string Hash(Stream s) {
        s.Position = 0;
        using (SHA256 h = SHA256.Create())
            return BitConverter.ToString(h.ComputeHash(s)).Replace("-", "").ToLowerInvariant();
    }
    static void ReadExactly(Stream s, byte[] b, int n) {
        int done = 0;
        while (done < n) {
            int got = s.Read(b, done, n - done);
            if (got == 0) throw new InvalidDataException("补丁数据不完整。");
            done += got;
        }
    }
    static byte[] Exact(BinaryReader r, int n) {
        byte[] b = new byte[n]; ReadExactly(r.BaseStream, b, n); return b;
    }
    static string Hex(byte[] b) { return BitConverter.ToString(b).Replace("-", "").ToLowerInvariant(); }
    static void Apply(string source, string target, Action<string> status) {
        source = Path.GetFullPath(source); target = Path.GetFullPath(target);
        if (String.Equals(source, target, StringComparison.OrdinalIgnoreCase))
            throw new IOException("输出文件必须与原版 ISO 分开保存。");
        if (File.Exists(target)) throw new IOException("输出文件已存在，请选择新的文件名。");
        string partial = target + ".partial";
        if (File.Exists(partial)) throw new IOException("同名未完成文件已存在，请选择新的输出文件名。");
        using (FileStream src = new FileStream(source, FileMode.Open, FileAccess.Read, FileShare.Read)) {
            status("正在核对原版 ISO，请稍候……");
            if (src.Length != SourceSize || Hash(src) != SourceHash)
                throw new InvalidDataException("原版 ISO 不匹配。仅支持 ULJM05858 / 01.00，1,192,558,592 字节的指定日版镜像。\r\n不会修改此文件。请参阅说明中的 SHA-256。");
            using (Stream resource = Assembly.GetExecutingAssembly().GetManifestResourceStream("delta.gz"))
            using (GZipStream gz = new GZipStream(resource, CompressionMode.Decompress))
            using (BinaryReader r = new BinaryReader(gz, Encoding.UTF8)) {
                if (Encoding.ASCII.GetString(Exact(r, 8)) != "GRCXOR01" || r.ReadUInt32() != 1)
                    throw new InvalidDataException("补丁格式错误。");
                long inputSize = r.ReadInt64(), outputSize = r.ReadInt64();
                if (inputSize != SourceSize || outputSize != TargetSize || Hex(Exact(r, 32)) != SourceHash || Hex(Exact(r, 32)) != TargetHash)
                    throw new InvalidDataException("补丁版本信息不一致。");
                uint count = r.ReadUInt32();
                if (count > 100000) throw new InvalidDataException("补丁记录数量错误。");
                using (FileStream dst = new FileStream(partial, FileMode.CreateNew, FileAccess.ReadWrite, FileShare.None)) {
                    status("正在生成汉化 ISO；原版文件保持不变……");
                    src.Position = 0; src.CopyTo(dst, 1024 * 1024); dst.SetLength(TargetSize);
                    byte[] xor = new byte[65536], basis = new byte[65536];
                    long previous = 0;
                    for (uint i = 0; i < count; i++) {
                        long offset = r.ReadInt64(); uint remaining = r.ReadUInt32();
                        if (remaining == 0 || offset < previous || offset > TargetSize - remaining)
                            throw new InvalidDataException("补丁记录范围错误。");
                        previous = offset + remaining;
                        dst.Position = offset;
                        while (remaining > 0) {
                            int n = (int)Math.Min((uint)xor.Length, remaining);
                            ReadExactly(gz, xor, n); Array.Clear(basis, 0, n);
                            int available = (int)Math.Min((long)n, Math.Max(0, SourceSize - offset));
                            if (available > 0) { src.Position = offset; ReadExactly(src, basis, available); }
                            for (int k = 0; k < n; k++) xor[k] ^= basis[k];
                            dst.Write(xor, 0, n); offset += n; remaining -= (uint)n;
                        }
                    }
                    if (gz.ReadByte() != -1) throw new InvalidDataException("补丁含有多余数据。");
                    dst.Flush(true); status("正在完整校验汉化 ISO……");
                    if (dst.Length != TargetSize || Hash(dst) != TargetHash)
                        throw new InvalidDataException("输出校验失败，未完成文件已保留，请勿使用。");
                }
            }
        }
        File.Move(partial, target);
        status("汉化 ISO 已生成并通过 SHA-256 校验。");
    }

    [STAThread] static int Main(string[] args) {
        if (args.Length == 3 && args[0] == "--apply") {
            try { Apply(args[1], args[2], Console.WriteLine); return 0; }
            catch (Exception e) { Console.Error.WriteLine(e.Message); return 1; }
        }
        Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false);
        try {
            string source, target;
            using (OpenFileDialog pick = new OpenFileDialog()) {
                pick.Title = "选择 ULJM05858 日版原始 ISO"; pick.Filter = "PSP ISO (*.iso)|*.iso";
                if (pick.ShowDialog() != DialogResult.OK) return 0; source = pick.FileName;
            }
            using (SaveFileDialog save = new SaveFileDialog()) {
                save.Title = "另存为汉化 ISO"; save.Filter = "PSP ISO (*.iso)|*.iso";
                save.InitialDirectory = Path.GetDirectoryName(source);
                save.FileName = Path.GetFileNameWithoutExtension(source) + "_简体中文_N2_v1.0.iso";
                save.OverwritePrompt = false;
                if (save.ShowDialog() != DialogResult.OK) return 0; target = save.FileName;
            }
            using (Form progress = new Form()) {
                progress.Text = Caption; progress.ClientSize = new Size(535, 105);
                progress.StartPosition = FormStartPosition.CenterScreen;
                progress.FormBorderStyle = FormBorderStyle.FixedDialog; progress.ControlBox = false;
                Label label = new Label(); label.SetBounds(20, 18, 500, 35); progress.Controls.Add(label);
                ProgressBar bar = new ProgressBar(); bar.SetBounds(20, 62, 495, 20);
                bar.Style = ProgressBarStyle.Marquee; progress.Controls.Add(bar); progress.Show();
                Apply(source, target, delegate(string s) { label.Text = s; Application.DoEvents(); });
                progress.Close();
            }
            MessageBox.Show("汉化 ISO 已生成并通过完整校验：\r\n" + target +
                "\r\n\r\n原版 ISO 已保留。补丁仅完成离线验证，尚未进行游戏运行测试。", Caption, MessageBoxButtons.OK, MessageBoxIcon.Information);
            return 0;
        } catch (Exception e) {
            MessageBox.Show(e.Message + "\r\n\r\n原版 ISO 不会被修改。若存在 .partial 文件，请保留以便排查。", Caption, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
