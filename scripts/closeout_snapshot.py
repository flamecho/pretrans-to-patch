"""Windows metadata-only inventory; no content reads, deletion or recycling."""

import argparse
import ctypes
import json
import os
from pathlib import Path
from ctypes import wintypes


class FileInfo(ctypes.Structure):
    _fields_ = [
        ('attributes', wintypes.DWORD),
        ('creation', wintypes.FILETIME),
        ('access', wintypes.FILETIME),
        ('write', wintypes.FILETIME),
        ('volume', wintypes.DWORD),
        ('size_high', wintypes.DWORD),
        ('size_low', wintypes.DWORD),
        ('links', wintypes.DWORD),
        ('index_high', wintypes.DWORD),
        ('index_low', wintypes.DWORD),
    ]


def filetime(value):
    return (value.dwHighDateTime << 32) | value.dwLowDateTime


def inspect_path(path, *, exclusive=False):
    """Use shared attribute handles for ancestors, exclusive read probes for targets."""
    if os.name != 'nt':
        raise OSError('Windows is required for native file identity and link counts')
    path = Path(path)
    if not path.is_absolute():
        raise ValueError('An absolute registered path is required')
    attributes = path.lstat().st_file_attributes
    if attributes & 0x400:
        raise OSError('Reparse point refused: ' + str(path))
    directory = bool(attributes & 0x10)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.GetFileInformationByHandle.argtypes = [wintypes.HANDLE, ctypes.POINTER(FileInfo)]
    kernel.GetFileInformationByHandle.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.CreateFileW(
        str(path), 0x80000000 if exclusive else 0x80, 0 if exclusive else 7,
        None, 3, 0x00200000 | (0x02000000 if directory else 0), None,
    )
    if handle == ctypes.c_void_p(-1).value:
        raise OSError(ctypes.get_last_error(), 'Cannot inspect/probe: ' + str(path))
    try:
        info = FileInfo()
        if not kernel.GetFileInformationByHandle(handle, ctypes.byref(info)):
            raise OSError(ctypes.get_last_error(), 'Cannot obtain metadata: ' + str(path))
        if info.attributes & 0x400 or bool(info.attributes & 0x10) != directory:
            raise OSError('Path type changed or became a reparse point: ' + str(path))
        if not directory and info.links != 1:
            raise OSError('File hard links refused: ' + str(path))
        return {
            'absolute_path': str(path), 'is_directory': directory,
            'bytes': 0 if directory else (info.size_high << 32) | info.size_low,
            'attributes': info.attributes, 'creation_filetime': filetime(info.creation),
            'write_filetime': filetime(info.write), 'volume_serial': info.volume,
            'file_index': (info.index_high << 32) | info.index_low,
            'link_count': info.links, 'exclusive_read_probe': exclusive,
        }
    finally:
        kernel.CloseHandle(handle)


def snapshot_tree(root):
    root = Path(root)
    if not root.is_absolute() or root.parent == root:
        raise ValueError('A non-volume-root absolute task directory is required')
    entries = []

    def visit(path):
        item = inspect_path(path, exclusive=True)
        item['relative_path'] = path.relative_to(root).as_posix()
        entries.append(item)
        if item['is_directory']:
            with os.scandir(path) as scan:
                names = sorted(entry.name for entry in scan)
            for name in names:
                visit(path / name)

    visit(root)
    if not entries[0]['is_directory']:
        raise ValueError('The task root must be a directory')
    return entries


def compare_snapshots(before, after):
    before_map = {item['relative_path']: item for item in before}
    after_map = {item['relative_path']: item for item in after}
    if len(before_map) != len(before) or len(after_map) != len(after):
        raise ValueError('Duplicate inventory paths')
    return {
        'missing': sorted(before_map.keys() - after_map.keys()),
        'added': sorted(after_map.keys() - before_map.keys()),
        'changed': [
            name for name in sorted(before_map.keys() & after_map.keys())
            if before_map[name] != after_map[name]
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--root', type=Path, help='exact authorized temporary root; metadata only')
    mode.add_argument('--self-test', action='store_true', help='in-memory comparison tests only')
    parser.add_argument('--output', type=Path, help='new metadata JSON; refuses existing files')
    args = parser.parse_args()
    if args.self_test:
        before = [{'relative_path': '.', 'bytes': 0}, {'relative_path': 'file', 'bytes': 3}]
        assert compare_snapshots(before, before) == {'missing': [], 'added': [], 'changed': []}
        assert compare_snapshots(before, before[:1])['missing'] == ['file']
        assert compare_snapshots(before[:1], before)['added'] == ['file']
        assert compare_snapshots(before, [before[0], {'relative_path': 'file', 'bytes': 4}])['changed'] == ['file']
        try:
            compare_snapshots([before[0], before[0]], before)
        except ValueError:
            pass
        else:
            raise AssertionError('Duplicate path not rejected')
        print('PASS: 5 synthetic snapshot comparisons; no filesystem access')
        return 0
    if args.output is None:
        parser.error('--root requires --output')
    entries = snapshot_tree(args.root)
    with args.output.open('x', encoding='utf-8', newline='\n') as handle:
        json.dump(entries, handle, ensure_ascii=False, indent=2)
        handle.write('\n')
    print(json.dumps({'files': sum(not item['is_directory'] for item in entries),
                      'directories_including_root': sum(item['is_directory'] for item in entries),
                      'bytes': sum(item['bytes'] for item in entries)}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
