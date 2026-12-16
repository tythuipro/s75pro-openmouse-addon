import ctypes, ctypes.wintypes as wt, time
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
print("handle", h, "err", ctypes.GetLastError(), flush=True)
assert h and h != 0xFFFFFFFFFFFFFFFF
IOCTL_GET_FEATURE = 0xB0192

def setfeat(body64):
    buf = ctypes.create_string_buffer(65)
    buf.raw = b"\x00" + bytes(body64[:64]).ljust(64, b"\x00")
    ok = hid.HidD_SetFeature(h, buf, 65)
    return ok, ctypes.GetLastError()

def getfeat_ioctl(bufsize, init64=None):
    buf = ctypes.create_string_buffer(max(bufsize,65))
    if init64 is not None:
        buf.raw = b"\x00" + bytes(init64[:64]).ljust(64, b"\x00") + bytes(max(0,bufsize-65))
    n = wt.DWORD(0)
    ok = k32.DeviceIoControl(h, IOCTL_GET_FEATURE, buf, bufsize, buf, bufsize, ctypes.byref(n), None)
    return ok, ctypes.GetLastError(), n.value, buf.raw[:bufsize]

def hx(b): return " ".join(f"{x:02x}" for x in b)

def pkt(b0,b1,extra=None):
    b = bytearray(64); b[0]=b0; b[1]=b1
    if extra:
        for off,v in extra.items(): b[off]=v
    return bytes(b)

for count in (3, 9):
    print(f"\n=== multi-read 04/F5 count={count} (official 44f280 style) ===", flush=True)
    req = pkt(0x04, 0xF5, {8: count})
    ok, err = setfeat(req); print("SetFeature", ok, err, flush=True)
    time.sleep(0.005)
    # first small GetFeature like official (len=count)
    ok, err, n, data = getfeat_ioctl(count, req)
    print(f"GetFeature len={count}: ok={ok} err={err} bytes={n} data={hx(data)}", flush=True)
    # retry full 65
    ok, err, n, data = getfeat_ioctl(65, req)
    print(f"GetFeature len=65: ok={ok} err={err} bytes={n} data={hx(data)}", flush=True)
    # continuation pulls
    for i in range(12):
        time.sleep(0.003)
        ok, err, n, data = getfeat_ioctl(65)
        body = data[1:] if len(data)>1 else data
        print(f" pull{i}: ok={ok} err={err} bytes={n} body[:16]={hx(body[:16])} body[62:]={hx(body[62:])}", flush=True)
        if not ok or n != 65:
            break
    ok, err = setfeat(pkt(0x04,0x02)); print("END 04/02 SetFeature", ok, err, flush=True)
    time.sleep(0.035)

k32.CloseHandle(h)
print("done", flush=True)
