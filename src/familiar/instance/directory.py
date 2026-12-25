# START_MODULE_CONTRACT: MOD-INPUT-DIRECTORY
# PURPOSE: Read file identities and change times together on filesystems where creation time hides an edit.
# PRD_REF: docs/PRD.md#INSTANCE
# INVARIANTS:
# - restoring the previous write time does not restore a file's change time [review: engine lead]
# - a sealed delivery lists regular descendants once with paths relative to its root [review: engine lead]
# - links are never treated as ordinary files [review: engine lead]
# CHANGES_WITH:
# - MOD-CLI-DIAGNOSTICS
# - MOD-FAMILY-WRITER
# :END_MODULE_CONTRACT
import os
import stat


def directory(path):
    """Direct children: kind, size, write time, identity, change time. Never follow links."""
    if os.name == 'nt':
        return _windows(path)
    with os.scandir(path) as entries:
        return {entry.name: (stat.S_IFMT(s.st_mode), s.st_size, s.st_mtime_ns, s.st_ino, s.st_ctime_ns)
                for entry in entries for s in [entry.stat(follow_symlinks=False)]}


def regular_files(root):
    """Delivery paths in manifest spelling. Never walk into a linked directory."""
    if root.resolve() != root:
        raise ValueError('linked desk root')
    found = {}

    def walk(folder, prefix):
        for name, row in directory(folder).items():
            if stat.S_ISDIR(row[0]):
                walk(folder / name, prefix + name + '/')
            elif stat.S_ISREG(row[0]):
                found[prefix + name] = row
            else:
                raise ValueError('linked desk output')
    walk(root, '')
    return found


if os.name == 'nt':
    import ctypes as c
    import struct
    from ctypes import wintypes as w

    _kernel = c.WinDLL('kernel32', use_last_error=True)
    _open = _kernel.CreateFileW
    _open.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
    _open.restype = w.HANDLE
    _query = _kernel.GetFileInformationByHandleEx
    _query.argtypes = [w.HANDLE, c.c_int, c.c_void_p, w.DWORD]
    _query.restype = w.BOOL
    _close = _kernel.CloseHandle
    _close.argtypes = [w.HANDLE]
    _close.restype = w.BOOL

    def _windows(path):
        # st_ctime on Windows is creation time. FILE_ID_BOTH_DIR_INFO also supplies
        # the NT change time, in 100 ns ticks, without opening every individual file.
        handle = _open(str(path), 1, 7, None, 3, 0x02000000, None)  # list, share all, open directory
        if handle == w.HANDLE(-1).value:
            raise c.WinError(c.get_last_error())
        result = {}
        try:
            buffer = c.create_string_buffer(65536)
            while _query(handle, 10, buffer, len(buffer)):  # FileIdBothDirectoryInfo
                at = 0
                while True:
                    step, write, change, size, flags, length, ino = struct.unpack_from(
                        '<I20xqqq8xII32xQ', buffer, at)
                    name = buffer[at + 104:at + 104 + length].decode('utf-16-le', 'surrogatepass')
                    if name not in ('.', '..'):
                        kind = (stat.S_IFLNK if flags & stat.FILE_ATTRIBUTE_REPARSE_POINT else
                                stat.S_IFDIR if flags & stat.FILE_ATTRIBUTE_DIRECTORY else stat.S_IFREG)
                        result[name] = (kind, size, (write - 116444736000000000) * 100, ino, change)
                    if not step:
                        break
                    at += step
            if c.get_last_error() != 18:  # ERROR_NO_MORE_FILES
                raise c.WinError(c.get_last_error())
        finally:
            _close(handle)
        return result
