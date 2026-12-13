"""Derive a progress-aware engine from the frozen v1.1 parser and patch logic."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import hashlib
import shutil
HERE = Path(__file__).resolve().parent
W = HERE.parent
text = (W / 'revision_v1_1/IsoPatchMembers.cs').read_text('utf-8-sig')
text = text[:text.index('    [STAThread] static int Main')] + '}\n'
text = text.replace('internal static class IsoPatchMembers', 'internal static class PatchEngine')
text = text.replace('    const string Caption = "GARNET CRADLE PSP 简体中文补丁 N2 v1.1";\n', '')
payload = W / 'build_v1_1/members.gz'
sha = hashlib.sha256(payload.read_bytes()).hexdigest()
assert sha == 'a79dc9bc844cfd929ca6bf770a4325f0b9952aff9f73158b2de00c18e57ea933'
text = text.replace('__DELTA_HASH__', sha)
start = text.index('    static byte[] HashFile(')
end = text.index('    static byte[] Pair32(', start)
text = text[:start] + _ptp_config.value('text_data_9081ab9b51') + text[end:]
start = text.index('    static void Apply(')
end = text.index('        using (Stream resource', start)
text = text[:start] + '    internal static void Apply(string source, string target, Action<PatchProgress> status, Func<bool> cancel) {\n        ValidatePaths(ref source, ref target);\n        Reporter report = new Reporter(status, cancel);\n        report.Send(0, "准备", "原版：" + source, true);\n        report.Send(0, "准备", "输出：" + target, true);\n        report.Send(1, "检查补丁", "正在检查内置补丁完整性……", true);\n        string partial = target + ".partial";\n        long expectedOutputSize = 0;\n' + text[end:]
text = text.replace(_ptp_config.value('original_text_346f3de679'), _ptp_config.value('replacement_text_1a52b17d12'))
text = text.replace('VerifyFiles(src, image, specs, false, status);', 'VerifyFiles(src, image, specs, false, report);')
text = text.replace('                long outputSize = Math.Max(src.Length, cursor);', '                long outputSize = Math.Max(src.Length, cursor);\n                expectedOutputSize = outputSize;\n                CheckSpace(target, outputSize); report.Check();')
text = text.replace(_ptp_config.value('original_text_6fd5b0072d'), _ptp_config.value('replacement_text_6daf0f8ab6'))
text = text.replace('                        using (SHA256 sha = SHA256.Create()) {\n                            while (at < s.NewSize)', '                        report.Send(68 + (int)(9 * patchDone / Math.Max(1L, patchTotal)), "合成汉化", "正在处理 " + s.Path, true);\n                        using (SHA256 sha = SHA256.Create()) {\n                            while (at < s.NewSize)')
text = text.replace('                                int n = (int)Math.Min(xor.Length, s.NewSize - at);', '                                report.Check();\n                                int n = (int)Math.Min(xor.Length, s.NewSize - at);')
text = text.replace('sha.TransformBlock(xor, 0, n, xor, 0); at += n;', 'sha.TransformBlock(xor, 0, n, xor, 0); at += n; patchDone += n;\n                                report.Send(68 + (int)(9 * patchDone / Math.Max(1L, patchTotal)), "合成汉化", "正在处理 " + s.Path, false);')
text = text.replace('                    dst.Flush(true);', '                    report.Send(78, "写入目录", "正在更新当前镜像的文件位置并写入磁盘……", true);\n                    dst.Flush(true);')
text = text.replace('VerifyFiles(dst, output, specs, true, status);', 'VerifyFiles(dst, output, specs, true, report);')
text = text.replace(_ptp_config.value('original_text_af0190912a'), _ptp_config.value('replacement_text_240e60a66d'))
assert 'Action<string>' not in text
(HERE / 'PatchEngine.cs').write_text(text, encoding='utf-8-sig')
dest = HERE / 'members.gz'
if dest.exists():
    assert hashlib.sha256(dest.read_bytes()).hexdigest() == sha
else:
    shutil.copyfile(payload, dest)
print('Prepared engine; unchanged embedded delta:', sha)
