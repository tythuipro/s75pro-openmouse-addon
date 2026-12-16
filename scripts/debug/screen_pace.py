import ctypes, ctypes.wintypes as wt, time, sys
sys.path.insert(0, r"C:\Users\kyanmi\Desktop\S75pro in openmouse")
import importlib.util
spec = importlib.util.spec_from_file_location("smoke", r"C:\Users\kyanmi\Desktop\S75pro in openmouse\s75pro-test.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

k32 = ctypes.windll.kernel32
k32.CreateFileW.restype = ctypes.c_void_p
k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p]
k32.WriteFile.restype = wt.BOOL
k32.ReadFile.restype = wt.BOOL

# find MI_02 path via SetupDi (reuse finder pattern with different MI)
setup = ctypes.WinDLL("setupapi.dll")
setup.SetupDiGetClassDevsW.restype = ctypes.c_void_p
setup.SetupDiGetClassDevsW.argtypes = [ctypes.c_void_p, wt.LPCWSTR, wt.HWND, wt.DWORD]
class GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_uint32), ("Data2", ctypes.c_ushort), ("Data3", ctypes.c_ushort), ("Data4", ctypes.c_ubyte*8)]
class SPDI(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("InterfaceClassGuid", GUID), ("Flags", wt.DWORD), ("Reserved", ctypes.c_size_t)]
setup.SetupDiEnumDeviceInterfaces.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(GUID), wt.DWORD, ctypes.c_void_p]
setup.SetupDiGetDeviceInterfaceDetailW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, ctypes.c_void_p]
guid = GUID(0x4D1E55B2, 0xF16F, 0x11CF, (ctypes.c_ubyte*8)(0x88,0xCB,0x00,0x11,0x11,0x00,0x00,0x30))
devs = setup.SetupDiGetClassDevsW(ctypes.byref(guid), None, None, 0x02|0x10)
path=None; i=0
while True:
    d=SPDI(); d.cbSize=ctypes.sizeof(d)
    if not setup.SetupDiEnumDeviceInterfaces(devs, None, ctypes.byref(guid), i, ctypes.byref(d)): break
    req=wt.DWORD(0)
    setup.SetupDiGetDeviceInterfaceDetailW(devs, ctypes.byref(d), None, 0, ctypes.byref(req), None)
    buf=ctypes.create_string_buffer(req.value); ctypes.cast(buf, ctypes.POINTER(wt.DWORD))[0]=8
    if setup.SetupDiGetDeviceInterfaceDetailW(devs, ctypes.byref(d), buf, req.value, ctypes.byref(req), None):
        p=ctypes.string_at(buf, req.value)[4:].decode("utf-16le",errors="replace").rstrip("\x00")
        if "VID_0C45&PID_800A&MI_02" in p.upper(): path=p; break
    i+=1
print("MI_02 path:", path)
h = k32.CreateFileW(path, 0xC0000000, 3, None, 3, 0x40000000, None)
print("handle", h, "err", ctypes.GetLastError())
assert h and h != 0xFFFFFFFFFFFFFFFF

kb = mod.S75Pro()
try:
    kb.cmd(0x18, label="begin")
    kb.cmd(0x72, count=16, b2=1, label="screen hdr 16 chunks slot1")
    # build one 4096 chunk: header byte0=1 frame, byte1=50, ff fill (same as codec for 1 black frame... frame area zeros)
    chunk = bytearray(b"\xff"*4096); chunk[0]=1; chunk[1]=50; chunk[256:256+64800]=b"\x00"*64800 if False else chunk[256:256+64800]
    # simpler: all zero frame area
    for k in range(256,4096): chunk[k]=0
    buf4097 = bytes([0]) + bytes(chunk)
    evt = k32.CreateEventW(None, 0, 0, None)
    class OVERLAPPED(ctypes.Structure):
        _fields_=[("Internal",ctypes.c_size_t),("InternalHigh",ctypes.c_size_t),("Offset",wt.DWORD),("OffsetHigh",wt.DWORD),("hEvent",wt.HANDLE)]
    for n in range(16):
        ov = OVERLAPPED(); ov.hEvent = evt
        written = wt.DWORD(0)
        t0=time.perf_counter()
        ok = k32.WriteFile(h, buf4097, len(buf4097), ctypes.byref(written), ctypes.byref(ov))
        werr = ctypes.GetLastError()
        if not ok and werr == 997:
            k32.WaitForSingleObject(evt, 2000)
        tw = (time.perf_counter()-t0)*1000
        # read with 300ms wait like official
        ov2 = OVERLAPPED(); ov2.hEvent = evt
        rbuf = ctypes.create_string_buffer(4097)
        readn = wt.DWORD(0)
        k32.ResetEvent(evt)
        ok2 = k32.ReadFile(h, rbuf, 4097, ctypes.byref(readn), ctypes.byref(ov2))
        err2 = ctypes.GetLastError()
        waited = k32.WaitForSingleObject(evt, 300)
        tr = (time.perf_counter()-t0)*1000
        got = None
        if waited == 0:
            k32.GetOverlappedResult(h, ctypes.byref(ov2), ctypes.byref(readn), 0)
            got = readn.value
        print(f"chunk{n}: write_ok={ok} werr={werr} written={written.value} write_ms={tw:.1f} read_ok={ok2} err={err2} wait_rc={waited} bytes={got} total_ms={tr:.1f} first16={rbuf.raw[:16].hex() if got else ''}", flush=True)
    kb.cmd(0x02, label="end")
finally:
    kb.close()
print("done")
