// Match internal game-file bytes, resolve the CURRENT ISO directories, then
// apply file-relative deltas. Never writes to the input ISO or launches a game.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Windows.Forms;

internal static class IsoPatchMembers {
    const int Sector = 2048;
    const string DeltaHash = "__DELTA_HASH__";
    const string Caption = "GARNET CRADLE PSP 简体中文补丁 N2 v1.1";
    sealed class Spec {
        public string Path;
        public long OldSize, NewSize;
        public byte[] OldHash, NewHash;
        public bool Changed { get { return OldSize != NewSize || !Equal(OldHash, NewHash); } }
    }
    sealed class Segment {
        public long RecordAt, Extent, Offset, Length;
        public int Attributes, Unit, Gap;
        public bool More;
        public long PhysicalEnd {
            get {
                if (Unit == 0 || Length == 0) return Offset + Length;
                long bytes = Unit * (long)Sector, last = (Length - 1) / bytes;
                return Offset + last * (Unit + Gap) * Sector + (Length - last * bytes);
            }
        }
    }
    sealed class IsoFile {
        public string Path;
        public readonly List<Segment> Segments = new List<Segment>();
        public long Length { get { long n = 0; foreach (Segment s in Segments) n = checked(n + s.Length); return n; } }
        public void ReadAt(Stream source, long offset, byte[] buffer, int count) {
            if (offset < 0 || offset > Length - count) throw Bad("游戏文件读取越界：" + Path);
            int done = 0;
            foreach (Segment s in Segments) {
                if (offset >= s.Length) { offset -= s.Length; continue; }
                while (done < count && offset < s.Length) {
                    long physical, limit;
                    if (s.Unit == 0) { physical = s.Offset + offset; limit = s.Length - offset; }
                    else {
                        long unit = s.Unit * (long)Sector;
                        physical = s.Offset + (offset / unit) * (s.Unit + s.Gap) * Sector + offset % unit;
                        limit = Math.Min(unit - offset % unit, s.Length - offset);
                    }
                    int n = (int)Math.Min(count - done, limit);
                    source.Position = physical; ReadExactly(source, buffer, done, n);
                    done += n; offset += n;
                }
                offset = 0;
                if (done == count) return;
            }
            if (done != count) throw Bad("游戏文件片段不完整：" + Path);
        }
        public string PhysicalIdentity {
            get {
                StringBuilder b = new StringBuilder();
                foreach (Segment s in Segments) b.Append(s.Offset).Append(':').Append(s.Length).Append(':').Append(s.Unit).Append(':').Append(s.Gap).Append(';');
                return b.ToString();
            }
        }
    }
    sealed class Span {
        public long Start, End;
        public Span(long start, long end) { Start = start; End = end; }
    }
    sealed class IsoImage {
        public readonly Dictionary<string, IsoFile> Primary = new Dictionary<string, IsoFile>(StringComparer.OrdinalIgnoreCase);
        public readonly Dictionary<string, List<IsoFile>> Files = new Dictionary<string, List<IsoFile>>(StringComparer.OrdinalIgnoreCase);
        public readonly List<long> Descriptors = new List<long>();
        public readonly List<Span> Metadata = new List<Span>();
        public readonly List<long> DirectoryRecords = new List<long>();
        Stream Source;
        int Entries;

        public static IsoImage Read(Stream source) {
            IsoImage image = new IsoImage(); image.Source = source;
            image.Metadata.Add(new Span(0, 16L * Sector));
            bool primary = false, end = false;
            for (int sector = 16; sector < 272; sector++) {
                long position = sector * (long)Sector;
                byte[] d = ReadBytesAt(source, position, Sector);
                if (Encoding.ASCII.GetString(d, 1, 5) != "CD001" || d[6] != 1) throw Bad("不是有效的 PSP ISO9660 镜像。");
                image.Metadata.Add(new Span(position, position + Sector));
                if (d[0] == 255) { end = true; break; }
                if (d[0] != 1 && d[0] != 2) continue;
                if (Both16(d, 128) != Sector) throw Bad("ISO 逻辑扇区大小不受支持。");
                image.Descriptors.Add(position);
                long pathSize = Both32(d, 132);
                foreach (long p in new long[] { LE32(d, 140), LE32(d, 144), BE32(d, 148), BE32(d, 152) }) {
                    if (p != 0 && pathSize != 0) {
                        CheckRange(source, p * Sector, pathSize);
                        image.Metadata.Add(new Span(p * Sector, p * Sector + pathSize));
                    }
                }
                bool usePrimary = d[0] == 1 && !primary;
                if (usePrimary) primary = true;
                bool joliet = d[0] == 2 && d[88] == 0x25 && d[89] == 0x2f && (d[90] == 0x40 || d[90] == 0x43 || d[90] == 0x45);
                if (d[156] < 34 || (d[181] & 2) == 0) throw Bad("ISO 根目录记录错误。");
                image.Walk(Both32(d, 158), d[157], Both32(d, 166), "", joliet, usePrimary, new HashSet<long>(), 0);
            }
            if (!primary || !end) throw Bad("ISO 卷描述信息不完整。");
            return image;
        }
        void AddFile(IsoFile f, Dictionary<string, bool> names, bool primary) {
            if (names.ContainsKey(f.Path)) throw Bad("ISO 存在重名文件，无法安全定位：" + f.Path);
            names.Add(f.Path, true);
            if (primary) {
                if (Primary.ContainsKey(f.Path)) throw Bad("ISO 主目录文件重名：" + f.Path);
                Primary.Add(f.Path, f);
            }
            List<IsoFile> aliases;
            if (!Files.TryGetValue(f.Path, out aliases)) { aliases = new List<IsoFile>(); Files.Add(f.Path, aliases); }
            aliases.Add(f);
        }
        void Walk(long extent, int attributes, long length, string parent, bool joliet, bool primary, HashSet<long> stack, int depth) {
            if (depth > 32 || length < 34 || length > 16 * 1024 * 1024) throw Bad("ISO 目录结构异常。");
            long offset = checked((extent + attributes) * Sector);
            CheckRange(Source, extent * Sector, attributes * (long)Sector + length);
            if (!stack.Add(offset)) throw Bad("ISO 目录存在循环引用。");
            Metadata.Add(new Span(extent * Sector, offset + length));
            byte[] raw = ReadBytesAt(Source, offset, (int)length);
            Dictionary<string, bool> names = new Dictionary<string, bool>(StringComparer.OrdinalIgnoreCase);
            IsoFile pending = null;
            for (int at = 0; at < raw.Length;) {
                int n = raw[at];
                if (n == 0) { at = ((at / Sector) + 1) * Sector; continue; }
                if (n < 34 || at > raw.Length - n || at % Sector + n > Sector) throw Bad("ISO 目录记录越界。");
                int nameLength = raw[at + 32];
                if (nameLength == 0 || 33 + nameLength > n) throw Bad("ISO 文件名记录错误。");
                DirectoryRecords.Add(offset + at);
                bool special = nameLength == 1 && (raw[at + 33] == 0 || raw[at + 33] == 1);
                if (!special) {
                    string name;
                    if (joliet) {
                        if (nameLength % 2 != 0) throw Bad("Joliet 文件名编码错误。");
                        name = Encoding.BigEndianUnicode.GetString(raw, at + 33, nameLength);
                    } else {
                        for (int i = 0; i < nameLength; i++) if (raw[at + 33 + i] > 127) throw Bad("ISO 主目录文件名编码错误。");
                        name = Encoding.ASCII.GetString(raw, at + 33, nameLength);
                    }
                    name = CanonicalSegment(name);
                    string path = parent + "/" + name;
                    bool directory = (raw[at + 25] & 2) != 0;
                    Segment s = new Segment(); s.RecordAt = offset + at; s.Extent = Both32(raw, at + 2);
                    s.Attributes = raw[at + 1]; s.Offset = checked((s.Extent + s.Attributes) * Sector);
                    s.Length = Both32(raw, at + 10); s.Unit = raw[at + 26]; s.Gap = raw[at + 27];
                    s.More = (raw[at + 25] & 0x80) != 0;
                    if (s.Unit == 0 && s.Gap != 0) throw Bad("ISO 交错参数错误。");
                    CheckRange(Source, s.Extent * Sector, s.Attributes * (long)Sector);
                    CheckRange(Source, s.Offset, s.PhysicalEnd - s.Offset);
                    if (++Entries > 100000) throw Bad("ISO 目录条目过多。");
                    if (directory) {
                        if (pending != null || s.More || s.Unit != 0) throw Bad("ISO 目录分段异常。");
                        if (names.ContainsKey(path)) throw Bad("ISO 目录重名：" + path);
                        names.Add(path, true);
                        Walk(s.Extent, s.Attributes, s.Length, path, joliet, primary, stack, depth + 1);
                    } else {
                        if (pending == null) { pending = new IsoFile(); pending.Path = path; }
                        if (pending.Path != path) throw Bad("ISO 多区段文件顺序错误。");
                        pending.Segments.Add(s);
                        if (s.More && (s.Length == 0 || s.Length % Sector != 0)) throw Bad("ISO 文件续段未对齐。");
                        if (!s.More) { AddFile(pending, names, primary); pending = null; }
                    }
                } else if (pending != null) throw Bad("ISO 文件续段被中断。");
                at += n;
            }
            if (pending != null) throw Bad("ISO 文件续段缺失。");
            stack.Remove(offset);
        }
        public bool CanWriteInPlace(string path, long length) {
            List<IsoFile> aliases = Files[path]; long start = -1;
            foreach (IsoFile f in aliases) {
                if (f.Length != length || f.Segments.Count != 1 || f.Segments[0].Unit != 0 || f.Segments[0].Attributes != 0) return false;
                long pos = f.Segments[0].Offset;
                if (start < 0) start = pos; else if (start != pos) return false;
            }
            foreach (Span m in Metadata) if (Overlaps(start, length, m.Start, m.End - m.Start)) return false;
            foreach (KeyValuePair<string, List<IsoFile>> pair in Files) {
                if (pair.Key == path) continue;
                foreach (IsoFile f in pair.Value) foreach (Segment s in f.Segments)
                    if (Overlaps(start, length, s.Extent * Sector, s.PhysicalEnd - s.Extent * Sector)) return false;
            }
            return true;
        }
    }
    sealed class Placement { public Spec Spec; public long Offset; public bool InPlace; }

    static InvalidDataException Bad(string message) { return new InvalidDataException(message); }
    static bool Equal(byte[] a, byte[] b) { if (a.Length != b.Length) return false; for (int i = 0; i < a.Length; i++) if (a[i] != b[i]) return false; return true; }
    static uint LE32(byte[] b, int at) { return (uint)b[at] | ((uint)b[at + 1] << 8) | ((uint)b[at + 2] << 16) | ((uint)b[at + 3] << 24); }
    static uint BE32(byte[] b, int at) { return ((uint)b[at] << 24) | ((uint)b[at + 1] << 16) | ((uint)b[at + 2] << 8) | b[at + 3]; }
    static uint Both32(byte[] b, int at) { uint n = LE32(b, at); if (n != BE32(b, at + 4)) throw Bad("ISO 大小端目录信息不一致。"); return n; }
    static int Both16(byte[] b, int at) { int n = b[at] | b[at + 1] << 8; if (n != (b[at + 2] << 8 | b[at + 3])) throw Bad("ISO 扇区信息不一致。"); return n; }
    static void CheckRange(Stream s, long at, long length) { if (at < 0 || length < 0 || at > s.Length - length) throw Bad("ISO 文件或目录超出当前镜像范围。"); }
    static bool Overlaps(long a, long n, long b, long m) { return n > 0 && m > 0 && a < b + m && b < a + n; }
    static long Align(long n) { return checked((n + Sector - 1) / Sector * Sector); }
    static void ReadExactly(Stream s, byte[] buffer, int at, int count) { while (count > 0) { int n = s.Read(buffer, at, count); if (n == 0) throw Bad("文件或补丁数据不完整。"); at += n; count -= n; } }
    static byte[] ReadBytesAt(Stream s, long at, int n) { CheckRange(s, at, n); s.Position = at; byte[] b = new byte[n]; ReadExactly(s, b, 0, n); return b; }
    static byte[] Exact(BinaryReader r, int n) { byte[] b = new byte[n]; ReadExactly(r.BaseStream, b, 0, n); return b; }
    static string Hex(byte[] b) { return BitConverter.ToString(b).Replace("-", "").ToLowerInvariant(); }
    static string CanonicalSegment(string name) {
        int semi = name.LastIndexOf(';');
        if (semi >= 0) { uint version; if (!UInt32.TryParse(name.Substring(semi + 1), out version)) throw Bad("ISO 文件版本号错误。"); name = name.Substring(0, semi); }
        if (name.Length == 0 || name == "." || name == ".." || name.IndexOfAny(new char[] { '/', '\\', '\0' }) >= 0) throw Bad("ISO 文件路径错误。");
        return name.ToUpperInvariant();
    }
    static string ReadPath(BinaryReader r) {
        uint length = r.ReadUInt32(); if (length == 0 || length > 4096) throw Bad("补丁路径长度错误。");
        string s = new UTF8Encoding(false, true).GetString(Exact(r, (int)length));
        if (!s.StartsWith("/") || s.IndexOf('\\') >= 0 || s.IndexOf("..", StringComparison.Ordinal) >= 0 || s != s.ToUpperInvariant()) throw Bad("补丁路径错误。");
        return s;
    }
    static byte[] HashFile(Stream source, IsoFile file) {
        using (SHA256 sha = SHA256.Create()) {
            byte[] buffer = new byte[1024 * 1024]; long at = 0;
            while (at < file.Length) { int n = (int)Math.Min(buffer.Length, file.Length - at); file.ReadAt(source, at, buffer, n); sha.TransformBlock(buffer, 0, n, buffer, 0); at += n; }
            sha.TransformFinalBlock(new byte[0], 0, 0); return sha.Hash;
        }
    }
    static void VerifyFiles(Stream source, IsoImage image, List<Spec> specs, bool patched, Action<string> status) {
        int count = 0; Dictionary<string, byte[]> cache = new Dictionary<string, byte[]>();
        foreach (Spec s in specs) {
            if (!image.Primary.ContainsKey(s.Path)) throw Bad("缺少游戏文件：" + s.Path);
            long size = patched ? s.NewSize : s.OldSize; byte[] expected = patched ? s.NewHash : s.OldHash;
            status((patched ? "正在回读汉化文件 " : "正在核对游戏文件 ") + (++count) + "/" + specs.Count + "：" + s.Path);
            foreach (IsoFile f in image.Files[s.Path]) {
                if (f.Length != size) throw Bad("游戏文件大小不匹配：" + s.Path);
                string key = f.PhysicalIdentity; byte[] actual;
                if (!cache.TryGetValue(key, out actual)) { actual = HashFile(source, f); cache.Add(key, actual); }
                if (!Equal(actual, expected)) throw Bad((patched ? "输出文件校验失败：" : "游戏文件内容不匹配：") + s.Path + "\r\n请使用内部游戏文件一致的 ULJM05858 / 01.00 日版原始 ISO。");
            }
        }
    }
    static byte[] Pair32(long value) {
        if (value < 0 || value > UInt32.MaxValue) throw Bad("ISO 记录大小超出格式范围。");
        uint n = (uint)value; return new byte[] { (byte)n, (byte)(n >> 8), (byte)(n >> 16), (byte)(n >> 24), (byte)(n >> 24), (byte)(n >> 16), (byte)(n >> 8), (byte)n };
    }
    static void AddWrite(SortedDictionary<long, byte[]> writes, long at, byte[] bytes) {
        byte[] old;
        if (writes.TryGetValue(at, out old)) { if (!Equal(old, bytes)) throw Bad("ISO 别名目录记录冲突。"); return; }
        foreach (KeyValuePair<long, byte[]> w in writes) if (Overlaps(at, bytes.Length, w.Key, w.Value.Length)) throw Bad("ISO 修改位置重叠。");
        writes.Add(at, bytes);
    }
    static void Apply(string source, string target, Action<string> status) {
        source = Path.GetFullPath(source); target = Path.GetFullPath(target);
        if (String.Equals(source, target, StringComparison.OrdinalIgnoreCase)) throw new IOException("输出文件必须与原始 ISO 分开保存。");
        if (File.Exists(target)) throw new IOException("输出文件已存在，请选择新的文件名。");
        string partial = target + ".partial";
        if (File.Exists(partial)) throw new IOException("同名未完成文件已存在，请选择新的输出文件名。");
        using (Stream resource = Assembly.GetExecutingAssembly().GetManifestResourceStream("members.gz")) {
            if (resource == null) throw Bad("内嵌补丁不存在。");
            using (SHA256 sha = SHA256.Create()) if (Hex(sha.ComputeHash(resource)) != DeltaHash) throw Bad("内嵌补丁校验失败。");
            resource.Position = 0;
            using (GZipStream gz = new GZipStream(resource, CompressionMode.Decompress))
            using (BinaryReader r = new BinaryReader(gz, Encoding.UTF8))
            using (FileStream src = new FileStream(source, FileMode.Open, FileAccess.Read, FileShare.Read)) {
                if (Encoding.ASCII.GetString(Exact(r, 8)) != "GRCFIL01" || r.ReadUInt32() != 1) throw Bad("补丁格式不匹配。");
                uint count = r.ReadUInt32(); if (count == 0 || count > 1024) throw Bad("补丁文件清单错误。");
                List<Spec> specs = new List<Spec>(); Dictionary<string, Spec> byPath = new Dictionary<string, Spec>(StringComparer.OrdinalIgnoreCase);
                for (uint i = 0; i < count; i++) {
                    Spec s = new Spec(); s.Path = ReadPath(r); s.OldSize = r.ReadInt64(); s.OldHash = Exact(r, 32); s.NewSize = r.ReadInt64(); s.NewHash = Exact(r, 32);
                    if (s.OldSize < 0 || s.NewSize < 0 || byPath.ContainsKey(s.Path)) throw Bad("补丁文件清单重复或损坏。");
                    byPath.Add(s.Path, s); specs.Add(s);
                }
                uint patchCount = r.ReadUInt32(); if (patchCount == 0 || patchCount > count) throw Bad("补丁对象数量错误。");
                List<Spec> changed = new List<Spec>(); HashSet<string> seen = new HashSet<string>();
                for (uint i = 0; i < patchCount; i++) {
                    string path = ReadPath(r); Spec s;
                    if (!seen.Add(path) || !byPath.TryGetValue(path, out s) || !s.Changed) throw Bad("补丁对象清单错误。");
                    changed.Add(s);
                }
                foreach (Spec s in specs) if (s.Changed != seen.Contains(s.Path)) throw Bad("补丁对象清单不完整。");
                status("正在读取当前 ISO 的实际文件位置……");
                IsoImage image = IsoImage.Read(src);
                VerifyFiles(src, image, specs, false, status);
                List<Placement> placements = new List<Placement>();
                SortedDictionary<long, byte[]> writes = new SortedDictionary<long, byte[]>();
                long cursor = Align(src.Length);
                foreach (Spec s in changed) {
                    Placement p = new Placement(); p.Spec = s;
                    p.InPlace = s.NewSize == s.OldSize && image.CanWriteInPlace(s.Path, s.OldSize);
                    p.Offset = p.InPlace ? image.Primary[s.Path].Segments[0].Offset : cursor;
                    if (!p.InPlace) {
                        cursor = Align(checked(cursor + s.NewSize));
                        foreach (IsoFile alias in image.Files[s.Path]) {
                            long logical = 0;
                            for (int i = 0; i < alias.Segments.Count; i++) {
                                Segment seg = alias.Segments[i];
                                long n = i == alias.Segments.Count - 1 ? s.NewSize - logical : seg.Length;
                                if (n <= 0 || (p.Offset + logical) % Sector != 0) throw Bad("ISO 文件续段无法安全重排：" + s.Path);
                                byte[] field = new byte[16]; Array.Copy(Pair32((p.Offset + logical) / Sector), 0, field, 0, 8); Array.Copy(Pair32(n), 0, field, 8, 8);
                                AddWrite(writes, seg.RecordAt + 2, field);
                                if (seg.Attributes != 0) AddWrite(writes, seg.RecordAt + 1, new byte[1]);
                                if (seg.Unit != 0 || seg.Gap != 0) AddWrite(writes, seg.RecordAt + 26, new byte[2]);
                                logical += n;
                            }
                            if (logical != s.NewSize) throw Bad("ISO 文件续段长度不一致。");
                        }
                    }
                    placements.Add(p);
                }
                long outputSize = Math.Max(src.Length, cursor);
                foreach (long descriptor in image.Descriptors) AddWrite(writes, descriptor + 80, Pair32(outputSize / Sector));
                foreach (Placement p in placements) if (p.InPlace) foreach (KeyValuePair<long, byte[]> w in writes)
                    if (Overlaps(p.Offset, p.Spec.NewSize, w.Key, w.Value.Length)) throw Bad("文件位置与 ISO 目录位置重叠。");
                using (FileStream dst = new FileStream(partial, FileMode.CreateNew, FileAccess.ReadWrite, FileShare.None)) {
                    status("核对通过，正在另存汉化 ISO……"); src.Position = 0; src.CopyTo(dst, 1024 * 1024); dst.SetLength(outputSize);
                    byte[] xor = new byte[65536], basis = new byte[65536];
                    foreach (Placement p in placements) {
                        Spec s = p.Spec; IsoFile original = image.Primary[s.Path]; dst.Position = p.Offset; long at = 0;
                        using (SHA256 sha = SHA256.Create()) {
                            while (at < s.NewSize) {
                                int n = (int)Math.Min(xor.Length, s.NewSize - at); ReadExactly(gz, xor, 0, n); Array.Clear(basis, 0, n);
                                int available = (int)Math.Min(n, Math.Max(0, s.OldSize - at));
                                if (available > 0) original.ReadAt(src, at, basis, available);
                                for (int k = 0; k < n; k++) xor[k] ^= basis[k];
                                dst.Write(xor, 0, n); sha.TransformBlock(xor, 0, n, xor, 0); at += n;
                            }
                            sha.TransformFinalBlock(new byte[0], 0, 0); if (!Equal(sha.Hash, s.NewHash)) throw Bad("文件差分回读校验失败：" + s.Path);
                        }
                    }
                    if (gz.ReadByte() != -1) throw Bad("补丁末尾存在多余数据。");
                    foreach (KeyValuePair<long, byte[]> w in writes) { dst.Position = w.Key; dst.Write(w.Value, 0, w.Value.Length); }
                    dst.Flush(true);
                    IsoImage output = IsoImage.Read(dst); VerifyFiles(dst, output, specs, true, status);
                }
            }
        }
        File.Move(partial, target); status("汉化 ISO 已生成，内部游戏文件全部校验通过。");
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
                pick.Title = "选择 ULJM05858 日版 ISO（按内部游戏文件核对）"; pick.Filter = "PSP ISO (*.iso)|*.iso";
                if (pick.ShowDialog() != DialogResult.OK) return 0; source = pick.FileName;
            }
            using (SaveFileDialog save = new SaveFileDialog()) {
                save.Title = "另存为汉化 ISO"; save.Filter = "PSP ISO (*.iso)|*.iso";
                save.InitialDirectory = Path.GetDirectoryName(source);
                save.FileName = Path.GetFileNameWithoutExtension(source) + "_简体中文_N2_v1.1.iso"; save.OverwritePrompt = false;
                if (save.ShowDialog() != DialogResult.OK) return 0; target = save.FileName;
            }
            using (Form progress = new Form()) {
                progress.Text = Caption; progress.ClientSize = new Size(655, 120); progress.StartPosition = FormStartPosition.CenterScreen;
                progress.FormBorderStyle = FormBorderStyle.FixedDialog; progress.ControlBox = false;
                Label label = new Label(); label.SetBounds(18, 16, 620, 55); progress.Controls.Add(label);
                ProgressBar bar = new ProgressBar(); bar.SetBounds(18, 82, 617, 20); bar.Style = ProgressBarStyle.Marquee; progress.Controls.Add(bar); progress.Show();
                Apply(source, target, delegate(string s) { label.Text = s; Application.DoEvents(); }); progress.Close();
            }
            MessageBox.Show("汉化 ISO 已生成，内部游戏文件校验通过：\r\n" + target + "\r\n\r\n原版 ISO 已保留。实际游玩仍待验收。", Caption, MessageBoxButtons.OK, MessageBoxIcon.Information); return 0;
        } catch (Exception e) {
            MessageBox.Show(e.Message + "\r\n\r\n原版 ISO 不会被修改。若生成了 .partial 文件，请保留以便排查。", Caption, MessageBoxButtons.OK, MessageBoxIcon.Error); return 1;
        }
    }
}
