# -*- coding: utf-8 -*-
"""用 ctypes 直接调 IShellLink 生成桌面快捷方式（不依赖 pywin32）。"""
import ctypes
from ctypes import wintypes

HRESULT = ctypes.c_long
CLSCTX_INPROC_SERVER = 1


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_uint),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def guid_from_string(s):
    g = GUID()
    hr = ctypes.windll.ole32.CLSIDFromString(ctypes.c_wchar_p(s), ctypes.byref(g))
    if hr != 0:
        raise OSError("CLSIDFromString failed: %s" % s)
    return g


CLSID_ShellLink = guid_from_string("{00021401-0000-0000-C000-000000000046}")
IID_IShellLinkW = guid_from_string("{000214F9-0000-0000-C000-000000000046}")
IID_IPersistFile = guid_from_string("{0000010B-0000-0000-C000-000000000046}")

ole32 = ctypes.windll.ole32
ole32.CoInitialize(None)


def vfn(ptr, index, restype, *argtypes):
    """取 COM 接口 vtable 第 index 个函数"""
    vtbl = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    addr = vtbl[index]
    proto = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)
    return proto(addr)


def check(hr, what):
    if hr < 0:
        raise OSError("%s failed: 0x%08X" % (what, hr & 0xFFFFFFFF))


def make_shortcut(lnk_path, target, workdir=None, icon=None, desc=None):
    link = ctypes.c_void_p()
    check(
        ole32.CoCreateInstance(
            ctypes.byref(CLSID_ShellLink),
            None,
            CLSCTX_INPROC_SERVER,
            ctypes.byref(IID_IShellLinkW),
            ctypes.byref(link),
        ),
        "CoCreateInstance",
    )

    # IShellLinkW vtable: 20 SetPath, 9 SetWorkingDirectory, 7 SetDescription, 17 SetIconLocation
    check(vfn(link, 20, HRESULT, wintypes.LPCWSTR)(link, target), "SetPath")
    if workdir:
        check(vfn(link, 9, HRESULT, wintypes.LPCWSTR)(link, workdir), "SetWorkingDirectory")
    if desc:
        check(vfn(link, 7, HRESULT, wintypes.LPCWSTR)(link, desc), "SetDescription")
    if icon:
        check(vfn(link, 17, HRESULT, wintypes.LPCWSTR, ctypes.c_int)(link, icon, 0), "SetIconLocation")

    pf = ctypes.c_void_p()
    check(
        vfn(link, 0, HRESULT, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))(
            link, ctypes.byref(IID_IPersistFile), ctypes.byref(pf)
        ),
        "QueryInterface(IPersistFile)",
    )
    # IPersistFile vtable: 6 Save
    check(vfn(pf, 6, HRESULT, wintypes.LPCWSTR, wintypes.BOOL)(pf, lnk_path, True), "Save")

    vfn(pf, 2, ctypes.c_ulong)(pf)
    vfn(link, 2, ctypes.c_ulong)(link)
    return lnk_path


if __name__ == "__main__":
    import os
    import sys

    exe = sys.argv[1]
    desk = os.path.join(os.environ["USERPROFILE"], "Desktop")
    out = os.path.join(desk, "Aura Studio.lnk")
    make_shortcut(out, exe, os.path.dirname(exe), exe, "Aura Studio - ROG 键盘灯效编辑器")
    print("OK" if os.path.exists(out) else "FAILED", out, os.path.getsize(out) if os.path.exists(out) else "")
