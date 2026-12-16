import ctypes, ctypes.wintypes as wt, time, sys
hid = ctypes.WinDLL("hid.dll")
k32 = ctypes.windll.kernel32
k32.CreateFileW.restype = ctypes.c_void_p
k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p]
hid.HidD_SetFeature.restype = wt.BOOL
hid.HidD_SetFeature.argtypes=[ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
k32.DeviceIoControl.restype = wt.BOOL
k32.DeviceIoControl.argtypes=[ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
path = r"\\?\hid#vid_0c45&pid_800a&mi_03#7&33581e90&0&0000#{4d1e55b2-f16f-11cf-88cb-001111000030}"
h = k32.CreateFileW(path, 0xC0000000, 3, None, 3, 0x40000000, None)
assert h and h != 0xFFFFFFFFFFFFFFFF, ctypes.GetLastError()
IOCTL_GET_FEATURE = 0xB0192
count = int(sys.argv[1]) if len(sys.argv)>1 else 3
def setfeat(b64):
    buf = ctypes.create_string_buffer(65); buf.raw = b"\x00"+bytes(b64).ljust(64,b"\x00")
    return hid.HidD_SetFeature(h, buf, 65), ctypes.GetLastError()
def getfeat(size=65, init=None):
    buf = ctypes.create_string_buffer(65)
    if init: buf.raw = b"\x00"+bytes(init).ljust(64,b"\x00")
    n = wt.DWORD(0)
    ok = k32.DeviceIoControl(h, IOCTL_GET_FEATURE, buf, size, buf, size, ctypes.byref(n), None)
    return ok, ctypes.GetLastError(), n.value, buf.raw
def hx(b): return " ".join(f"{x:02x}" for x in b)
def pkt(b0,b1,extra=None):
    b=bytearray(64); b[0]=b0; b[1]=b1
    if extra:
        for k,v in extra.items(): b[k]=v
    return bytes(b)
req = pkt(0x04,0xF5,{8:count})
print("SetFeature F5 count",count, setfeat(req), flush=True)
time.sleep(0.005)
ok,err,n,data = getfeat(65, req)
print(f"header: ok={ok} err={err} bytes={n} body={hx(data[1:])}", flush=True)
stream = bytearray()
for i in range(14):
    time.sleep(0.003)
    ok,err,n,data = getfeat(65)
    body = data[1:65]
    print(f"pull{i}: ok={ok} err={err} bytes={n} body={hx(body)}", flush=True)
    if ok and n==64:
        stream += body
    if not ok or n != 64:
        break
print(f"stream len={len(stream)}", flush=True)
print("END:", setfeat(pkt(0x04,0x02)), flush=True)
time.sleep(0.035)
k32.CloseHandle(h)
print("done")
