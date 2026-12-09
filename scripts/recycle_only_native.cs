using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;

public static class PatchRecycleNative {
    [StructLayout(LayoutKind.Sequential)]
    private struct BY_HANDLE_FILE_INFORMATION {
        public uint FileAttributes;
        public uint CreationTimeLow;
        public uint CreationTimeHigh;
        public uint LastAccessTimeLow;
        public uint LastAccessTimeHigh;
        public uint LastWriteTimeLow;
        public uint LastWriteTimeHigh;
        public uint VolumeSerialNumber;
        public uint FileSizeHigh;
        public uint FileSizeLow;
        public uint NumberOfLinks;
        public uint FileIndexHigh;
        public uint FileIndexLow;
    }

    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    private static extern SafeFileHandle CreateFileW(string name, uint access, uint share, IntPtr security, uint creation, uint flags, IntPtr template);
    [DllImport("kernel32.dll", SetLastError=true)]
    private static extern bool GetFileInformationByHandle(SafeFileHandle handle, out BY_HANDLE_FILE_INFORMATION info);

    public static uint LinkCount(string path) {
        SafeFileHandle h = CreateFileW(path, 0x80, 0x7, IntPtr.Zero, 3, 0, IntPtr.Zero);
        if (h.IsInvalid) throw new Win32Exception(Marshal.GetLastWin32Error(), "Cannot inspect file links: " + path);
        try {
            BY_HANDLE_FILE_INFORMATION info;
            if (!GetFileInformationByHandle(h, out info)) throw new Win32Exception(Marshal.GetLastWin32Error(), "Cannot inspect file links: " + path);
            return info.NumberOfLinks;
        } finally { h.Dispose(); }
    }

    [ComImport, Guid("3AD05575-8857-4850-9277-11B85BDB8E09")]
    private class OperationClass {}

    [ComImport, Guid("947AAB5F-0A5C-4C13-B4D6-4BF7836FC9F8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IFileOperation {
        void Advise(ISink sink, out uint cookie);
        void Unadvise(uint cookie);
        void SetOperationFlags(uint flags);
        void SetProgressMessage(string msg);
        void SetProgressDialog(IntPtr dialog);
        void SetProperties(IntPtr changes);
        void SetOwnerWindow(IntPtr owner);
        void ApplyPropertiesToItem(IntPtr item);
        void ApplyPropertiesToItems(IntPtr items);
        void RenameItem(IntPtr item, string name, IntPtr sink);
        void RenameItems(IntPtr items, string name);
        void MoveItem(IntPtr item, IntPtr folder, string name, IntPtr sink);
        void MoveItems(IntPtr items, IntPtr folder);
        void CopyItem(IntPtr item, IntPtr folder, string name, IntPtr sink);
        void CopyItems(IntPtr items, IntPtr folder);
        void DeleteItem(IntPtr item, [MarshalAs(UnmanagedType.Interface)] ISink sink);
        void DeleteItems(IntPtr items);
        void NewItem(IntPtr folder, uint attributes, string name, string template, IntPtr sink);
        void PerformOperations();
        void GetAnyOperationsAborted([MarshalAs(UnmanagedType.Bool)] out bool aborted);
    }

    [ComVisible(true), Guid("04B0F1A7-9490-44BC-96E1-4296A31252E2"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface ISink {
        [PreserveSig] int StartOperations();
        [PreserveSig] int FinishOperations(int hr);
        [PreserveSig] int PreRenameItem(uint flags, IntPtr item, IntPtr name);
        [PreserveSig] int PostRenameItem(uint flags, IntPtr item, IntPtr name, int hr, IntPtr created);
        [PreserveSig] int PreMoveItem(uint flags, IntPtr item, IntPtr folder, IntPtr name);
        [PreserveSig] int PostMoveItem(uint flags, IntPtr item, IntPtr folder, IntPtr name, int hr, IntPtr created);
        [PreserveSig] int PreCopyItem(uint flags, IntPtr item, IntPtr folder, IntPtr name);
        [PreserveSig] int PostCopyItem(uint flags, IntPtr item, IntPtr folder, IntPtr name, int hr, IntPtr created);
        [PreserveSig] int PreDeleteItem(uint flags, IntPtr item);
        [PreserveSig] int PostDeleteItem(uint flags, IntPtr item, int hr, IntPtr created);
        [PreserveSig] int PreNewItem(uint flags, IntPtr folder, IntPtr name);
        [PreserveSig] int PostNewItem(uint flags, IntPtr folder, IntPtr name, IntPtr template, uint attrs, int hr, IntPtr created);
        [PreserveSig] int UpdateProgress(uint total, uint done);
        [PreserveSig] int ResetTimer();
        [PreserveSig] int PauseTimer();
        [PreserveSig] int ResumeTimer();
    }

    [ComVisible(true), ClassInterface(ClassInterfaceType.None)]
    public sealed class Sink : ISink {
        private const int Abort = unchecked((int)0x80004004);
        public int PreCount;
        public int PostCount;
        public int Result;
        public uint Flags;
        public int StartOperations() { return 0; }
        public int FinishOperations(int hr) { return 0; }
        public int PreRenameItem(uint f, IntPtr i, IntPtr n) { return Abort; }
        public int PostRenameItem(uint f, IntPtr i, IntPtr n, int hr, IntPtr c) { return 0; }
        public int PreMoveItem(uint f, IntPtr i, IntPtr d, IntPtr n) { return Abort; }
        public int PostMoveItem(uint f, IntPtr i, IntPtr d, IntPtr n, int hr, IntPtr c) { return 0; }
        public int PreCopyItem(uint f, IntPtr i, IntPtr d, IntPtr n) { return Abort; }
        public int PostCopyItem(uint f, IntPtr i, IntPtr d, IntPtr n, int hr, IntPtr c) { return 0; }
        public int PreDeleteItem(uint f, IntPtr i) { PreCount++; Flags=f; return (f & 0x80) != 0 ? 0 : Abort; }
        public int PostDeleteItem(uint f, IntPtr i, int hr, IntPtr c) { PostCount++; Result=hr; return 0; }
        public int PreNewItem(uint f, IntPtr d, IntPtr n) { return Abort; }
        public int PostNewItem(uint f, IntPtr d, IntPtr n, IntPtr t, uint a, int hr, IntPtr c) { return 0; }
        public int UpdateProgress(uint total, uint done) { return 0; }
        public int ResetTimer() { return 0; }
        public int PauseTimer() { return 0; }
        public int ResumeTimer() { return 0; }
    }

    [DllImport("shell32.dll", CharSet=CharSet.Unicode)]
    private static extern int SHCreateItemFromParsingName(string path, IntPtr context, ref Guid iid, out IntPtr item);

    [StructLayout(LayoutKind.Sequential)]
    private struct BinInfo { public uint size; public long bytes; public long items; }
    [DllImport("shell32.dll", CharSet=CharSet.Unicode)]
    private static extern int SHQueryRecycleBinW(string root, ref BinInfo info);
    public static long[] QueryBin(string volumeRoot = null) {
        BinInfo info = new BinInfo(); info.size = (uint)Marshal.SizeOf(typeof(BinInfo));
        Marshal.ThrowExceptionForHR(SHQueryRecycleBinW(volumeRoot, ref info));
        return new long[] { info.bytes, info.items };
    }

    public static uint Recycle(string path) {
        Guid iid = new Guid("43826D1E-E718-42EE-BC55-A1E261C37BFE");
        IntPtr item;
        Marshal.ThrowExceptionForHR(SHCreateItemFromParsingName(path, IntPtr.Zero, ref iid, out item));
        try {
            IFileOperation op = (IFileOperation)new OperationClass();
            Sink sink = new Sink();
            try {
                op.SetOperationFlags(0x00080000 | 0x0040 | 0x0004 | 0x0400 | 0x00100000 | 0x4000);
                op.DeleteItem(item, sink);
                op.PerformOperations();
                bool aborted;
                op.GetAnyOperationsAborted(out aborted);
                if (aborted || sink.PreCount != 1 || sink.PostCount != 1 || sink.Result < 0)
                    throw new InvalidOperationException(String.Format("Shell recycle rejected or incomplete (flags 0x{0:X}, pre {1}, post {2}, hr 0x{3:X8})", sink.Flags, sink.PreCount, sink.PostCount, sink.Result));
                return sink.Flags;
            } finally { Marshal.ReleaseComObject(op); GC.KeepAlive(sink); }
        } finally { Marshal.Release(item); }
    }
}
