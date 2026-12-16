import ctypes, ctypes.wintypes as wt, sys
hid = ctypes.WinDLL("hid.dll")
setup = ctypes.WinDLL("setupapi.dll")
GUID_HID = ctypes.ctypes if False else None
# HID GUID {4d1e55b2-f16f-11cf-88cb-001111000030}
class GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_uint32), ("Data2", ctypes.c_ushort), ("Data3", ctypes.c_ushort), ("Data4", ctypes.c_ubyte*8)]
guid = GUID(0x4d1e55b2, 0xf16f, 0x11cf, (ctypes.c_ubyte*8)(0x88,0xcb,0x00,0x11,0x11,0x00,0x00,0x30))
setup.SetupDiGetClassDevsW.restype = ctypes.c_void_p
setup.SetupDiEnumDeviceInterfaces.argtypes=[ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(GUID), wt.DWORD, ctypes.c_void_p]
setup.SetupDiGetDeviceInterfaceDetailW.argtypes=[ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, ctypes.c_void_p]
setup.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), wt.LPCWSTR, wt.HWND, wt.DWORD]
setup.SetupDiEnumDeviceInterfaces.restype = wt.BOOL
setup.SetupDiGetDeviceInterfaceDetailW.restype = wt.BOOL
DIGCF_PRESENT=2; DIGCF_DEVICEINTERFACE=0x10
devs = setup.SetupDiGetClassDevsW(ctypes.byref(guid), None, None, DIGCF_PRESENT|DIGCF_DEVICEINTERFACE)
print("devset", devs)
class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("InterfaceClassGuid", GUID), ("Flags", wt.DWORD), ("Reserved", ctypes.c_size_t)]
class SP_DEVINFO_DATA(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("ClassGuid", GUID), ("DevInst", wt.DWORD), ("Reserved", ctypes.c_size_t)]

class HIDP_CAPS(ctypes.Structure):
    _fields_ = [("UsagePage", ctypes.c_ushort), ("Usage", ctypes.c_ushort),
                ("InputReportByteLength", ctypes.c_ubyte), ("OutputReportByteLength", ctypes.c_ubyte),
                ("FeatureReportByteLength", ctypes.c_ubyte), ("Reserved", ctypes.c_ubyte*17),
                ("NumberLinkCollectionNodes", ctypes.c_ushort), ("NumberInputButtonCaps", ctypes.c_ushort),
                ("NumberInputValueCaps", ctypes.c_ushort), ("NumberOutputButtonCaps", ctypes.c_ushort),
                ("NumberOutputValueCaps", ctypes.c_ushort), ("NumberFeatureButtonCaps", ctypes.c_ushort),
                ("NumberFeatureValueCaps", ctypes.c_ushort)]

hid.HidD_GetPreparsedData.restype = wt.BOOL
hid.HidD_GetPreparsedData.argtypes=[wt.HANDLE, ctypes.POINTER(ctypes.c_void_p)]
hid.HidP_GetCaps.argtypes=[ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS)]
hid.HidD_FreePreparsedData.argtypes=[ctypes.c_void_p]
hid.HidP_GetCaps.restype = ctypes.c_long
hid.HidD_GetAttributes.restype = wt.BOOL
hid.HidD_GetProductString.restype = wt.BOOL
hid.HidD_GetManufacturerString.restype = wt.BOOL
hid.HidD_GetSerialNumberString.restype = wt.BOOL
hid.HidD_FreePreparsedData.restype = wt.BOOL
class HIDD_ATTRIBUTES(ctypes.Structure):
    _fields_=[("Size", wt.ULONG), ("VendorID", ctypes.c_ushort), ("ProductID", ctypes.c_ushort), ("VersionNumber", ctypes.c_ushort)]
hid.HidD_GetAttributes.argtypes=[wt.HANDLE, ctypes.POINTER(HIDD_ATTRIBUTES)]

ctypes.windll.kernel32.CreateFileW.restype = ctypes.c_void_p
ctypes.windll.kernel32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p]
ctypes.windll.kernel32.CloseHandle.argtypes=[ctypes.c_void_p]
def getstr(fn, h):
    buf = ctypes.create_unicode_buffer(512)
    if fn(h, buf, 512):
        return buf.value
    return f"<err {ctypes.GetLastError()}>"

i=0
while True:
    data = SP_DEVICE_INTERFACE_DATA(); data.cbSize = ctypes.sizeof(data)
    if not setup.SetupDiEnumDeviceInterfaces(devs, None, ctypes.byref(guid), i, ctypes.byref(data)):
        break
    req=wt.DWORD(0)
    setup.SetupDiGetDeviceInterfaceDetailW(devs, ctypes.byref(data), None, 0, ctypes.byref(req), None)
    buf = ctypes.create_string_buffer(req.value)
    # SP_DEVICE_INTERFACE_DETAIL_DATA_W: DWORD cbSize; WCHAR DevicePath[]
    ctypes.cast(buf, ctypes.POINTER(wt.DWORD))[0] = 8
    ok = setup.SetupDiGetDeviceInterfaceDetailW(devs, ctypes.byref(data), buf, req.value, ctypes.byref(req), None)
    if not ok:
        print(i, "detail fail", ctypes.GetLastError()); i+=1; continue
    raw = ctypes.string_at(buf, req.value)
    path = raw[4:].decode('utf-16le', errors='replace').rstrip('\x00')
    print(f"[{i}] {path}", flush=True)
    if "VID_0C45&PID_800A" in path.upper() and False:
        h = ctypes.windll.kernel32.CreateFileW(path, 0xC0000000, 0x3, None, 3, 0x40000000, None)
        print(f"\n[{i}] {path}")
        if h == wt.HANDLE(-1).value or not h:
            print("  CreateFile fail", ctypes.GetLastError()); i+=1; continue
        attr=HIDD_ATTRIBUTES(); attr.Size=ctypes.sizeof(attr)
        if hid.HidD_GetAttributes(h, ctypes.byref(attr)):
            print(f"  VID={attr.VendorID:04X} PID={attr.ProductID:04X} Ver={attr.VersionNumber:04X}")
        print("  Mfr:", getstr(hid.HidD_GetManufacturerString, h))
        print("  Prod:", getstr(hid.HidD_GetProductString, h))
        print("  Ser:", getstr(hid.HidD_GetSerialNumberString, h))
        pre = ctypes.c_void_p(0)
        print("  calling GetPreparsedData...", flush=True)
        ok = hid.HidD_GetPreparsedData(h, ctypes.byref(pre))
        print(f"  GetPreparsedData ok={ok} pre={pre.value}", flush=True)
        if ok:
            rawcaps = ctypes.create_string_buffer(256)
            hid.HidP_GetCaps.argtypes=[ctypes.c_void_p, ctypes.c_void_p]
            r=hid.HidP_GetCaps(pre.value, rawcaps)
            import struct as _st
            up,us = _st.unpack_from("<HH", rawcaps.raw, 0)
            il,ol,fl = rawcaps.raw[4],rawcaps.raw[5],rawcaps.raw[6]
            counts = _st.unpack_from("<7H", rawcaps.raw, 24)
            print(f"  GetCaps r={r:#x} UsagePage={up:04X} Usage={us:04X} InLen={il} OutLen={ol} FeatLen={fl} LinkNodes={counts[0]} InBtn={counts[1]} InVal={counts[2]} OutBtn={counts[3]} OutVal={counts[4]} FeatBtn={counts[5]} FeatVal={counts[6]}", flush=True)
            print("  skipping free", flush=True)
        else:
            print("  GetPreparsedData fail", ctypes.GetLastError())
        ctypes.windll.kernel32.CloseHandle(h)
    i+=1
print("total interfaces", i)
