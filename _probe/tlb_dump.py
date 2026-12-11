# -*- coding: utf-8 -*-
"""完整导出 AuraSdk 类型库：coclass / interface / 方法 / dispid / 参数类型"""
import ctypes, struct, sys
from ctypes import wintypes, c_void_p, c_uint, c_int, c_long, c_ulong, c_ushort, POINTER, byref

oleaut32 = ctypes.WinDLL('oleaut32', use_last_error=True)

class GUID(ctypes.Structure):
    _fields_ = [('Data1', c_uint), ('Data2', c_ushort), ('Data3', c_ushort), ('Data4', ctypes.c_ubyte * 8)]
    def __str__(self):
        d = ''.join('%02X' % b for b in self.Data4)
        return '{%08X-%04X-%04X-%s-%s}' % (self.Data1, self.Data2, self.Data3, d[:4], d[4:])

def vfn(ptr, idx, restype, *argtypes):
    vtbl = ctypes.cast(ptr, POINTER(c_void_p))[0]
    fp = ctypes.cast(vtbl, POINTER(c_void_p))[idx]
    return ctypes.CFUNCTYPE(restype, c_void_p, *argtypes)(fp)

LoadTypeLibEx = oleaut32.LoadTypeLibEx
LoadTypeLibEx.restype = ctypes.HRESULT
LoadTypeLibEx.argtypes = [wintypes.LPCWSTR, c_int, POINTER(c_void_p)]

DLL = r'C:\Program Files\ASUS\AuraSDK\AuraSdk_x64.dll'
tlb = c_void_p()
hr = LoadTypeLibEx(DLL, 0, byref(tlb))
if hr != 0:
    print('LoadTypeLibEx failed', hex(hr & 0xffffffff)); sys.exit(1)

get_count = vfn(tlb, 3, ctypes.HRESULT, POINTER(c_uint))
get_ti = vfn(tlb, 4, ctypes.HRESULT, c_uint, POINTER(c_void_p))
tdoc = vfn(tlb, 9, ctypes.HRESULT, c_uint, POINTER(c_void_p), POINTER(c_void_p), POINTER(c_ulong), POINTER(c_void_p))

cnt = c_uint()
get_count(tlb, byref(cnt))
print('TypeInfoCount =', cnt.value)
print('=' * 78)

def doc_of(ti, memid=-1):
    getdoc = vfn(ti, 14, ctypes.HRESULT, c_int, POINTER(c_void_p), POINTER(c_void_p), POINTER(c_ulong), POINTER(c_void_p))
    b = c_void_p(); d = c_void_p(); c1 = c_ulong(0); h1 = c_ulong(0)
    if getdoc(ti, memid, byref(b), byref(d), byref(c1), byref(h1)) == 0 and b.value:
        s = ctypes.wstring_at(b.value)
        oleaut32.SysFreeString(b)
        return s
    return ''

def names_of(ti, memid, n):
    if n <= 0:
        n = 1
    arr = (c_void_p * n)()
    pc = c_uint(0)
    fn = vfn(ti, 9, ctypes.HRESULT, c_int, POINTER(c_void_p), c_uint, POINTER(c_uint))
    if fn(ti, memid, ctypes.cast(arr, POINTER(c_void_p)), n, byref(pc)) != 0:
        return []
    out = []
    for i in range(pc.value):
        if arr[i]:
            out.append(ctypes.wstring_at(arr[i]))
            oleaut32.SysFreeString(ctypes.cast(arr[i], c_void_p))
    return out

VT = {0:'VT_EMPTY',1:'VT_NULL',2:'VT_I2',3:'VT_I4',4:'VT_R4',5:'VT_R8',6:'VT_CY',7:'VT_DATE',
      8:'VT_BSTR',9:'VT_DISPATCH',10:'VT_ERROR',11:'VT_BOOL',12:'VT_VARIANT',13:'VT_UNKNOWN',
      14:'VT_DECIMAL',16:'VT_I1',17:'VT_UI1',18:'VT_UI2',19:'VT_UI4',20:'VT_I8',21:'VT_UI8',
      22:'VT_INT',23:'VT_UINT',24:'VT_VOID',25:'VT_HRESULT',26:'VT_PTR',27:'VT_SAFEARRAY',
      28:'VT_CARRAY',29:'VT_USERDEFINED',30:'VT_LPSTR',31:'VT_LPWSTR',36:'VT_RECORD',64:'VT_FILETIME'}

def vtname(v):
    return VT.get(v & 0xff, 'vt%d' % v)

allinfo = []
for i in range(cnt.value):
    ti = c_void_p()
    get_ti(tlb, i, byref(ti))
    b = c_void_p(); d = c_void_p(); c1 = c_ulong(0); h1 = c_ulong(0)
    tdoc(tlb, i, byref(b), byref(d), byref(c1), byref(h1))
    nm = ctypes.wstring_at(b.value) if b.value else '?'
    if b.value: oleaut32.SysFreeString(b)

    ga = vfn(ti, 3, ctypes.HRESULT, POINTER(c_void_p))
    p = c_void_p()
    ga(ti, byref(p))
    raw = ctypes.string_at(p, 96)
    guid = GUID.from_buffer_copy(raw[0:16])
    cbSizeInst = struct.unpack_from('<I', raw, 40)[0]
    kind = struct.unpack_from('<i', raw, 44)[0]
    cFuncs = struct.unpack_from('<H', raw, 48)[0]
    cVars = struct.unpack_from('<H', raw, 50)[0]
    cImpl = struct.unpack_from('<H', raw, 52)[0]
    wFlags = struct.unpack_from('<H', raw, 58)[0]

    KIND = {0:'ENUM',1:'RECORD',2:'MODULE',3:'INTERFACE',4:'DISPATCH',5:'COCLASS',6:'ALIAS',7:'UNION'}
    print('[%2d] %-34s kind=%-9s cImpl=%-2d funcs=%d guid=%s' % (i, nm, KIND.get(kind, kind), cImpl, cFuncs, guid))
    allinfo.append(dict(idx=i, name=nm, kind=kind, guid=str(guid), imples=cImpl, funcs=cFuncs))

    # 实现的接口
    for k in range(cImpl):
        g = vfn(ti, 10, ctypes.HRESULT, c_uint, POINTER(c_ulong))
        href = c_ulong(0)
        if g(ti, k, byref(href)) == 0:
            gti = vfn(ti, 11, ctypes.HRESULT, c_ulong, POINTER(c_void_p))
            iti = c_void_p()
            # GetRefTypeInfo
            grt = vfn(ti, 11, ctypes.HRESULT, c_ulong, POINTER(c_void_p))
            if grt(ti, href, byref(iti)) == 0:
                print('        impl -> %s' % doc_of(iti))
                oleaut32.SysFreeString(ctypes.c_void_p())  # no-op safe

    if cFuncs and kind in (3, 4):
        for f in range(cFuncs):
            gfd = vfn(ti, 5, ctypes.HRESULT, c_uint, POINTER(c_void_p))
            pFD = c_void_p()
            if gfd(ti, f, byref(pFD)) != 0:
                continue
            fd = ctypes.string_at(pFD, 96)
            memid = struct.unpack_from('<i', fd, 0)[0]
            ik = struct.unpack_from('<i', fd, 28)[0]
            cParams = struct.unpack_from('<h', fd, 36)[0]
            retvt = struct.unpack_from('<H', fd, 48)[0]
            pnames = names_of(ti, memid, cParams + 1)
            fname = pnames[0] if pnames else '?'
            params = []
            for k in range(cParams):
                pv = struct.unpack_from('<H', fd, 16 + k * 32 + 8)[0]
                pn = pnames[k + 1] if k + 1 < len(pnames) else ''
                params.append('%s:%s' % (pn, vtname(pv)))
            IKN = {1:'METHOD',2:'PROPGET',4:'PROPPUT',8:'PROPPUTREF'}
            print('       [%d] %-28s %-9s ret=%-12s (%s)' % (memid, fname, IKN.get(ik, ik), vtname(retvt), ', '.join(params)))

print('=' * 78)
print('coclass:')
for it in allinfo:
    if it['kind'] == 5:
        print('   %-30s %s' % (it['name'], it['guid']))
print('interface:')
for it in allinfo:
    if it['kind'] in (3, 4):
        print('   %-30s %s' % (it['name'], it['guid']))
