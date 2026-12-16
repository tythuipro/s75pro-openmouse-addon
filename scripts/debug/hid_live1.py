import ctypes, ctypes.wintypes as wt, time
hid = ctypes.WinDLL("hid.dll")
ctypes.windll.kernel32.CreateFileW.restype = ctypes.c_void_p
ctypes.windll.kernel32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p]
hid.HidD_SetFeature.restype = wt.BOOL
hid.HidD_SetFeature.argtypes=[ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
hid.HidD_GetFeature.restype = wt.BOOL
hid.HidD_GetFeature.argtypes=[ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]

path = r"\\?\hid#vid_0c45&pid_800a&mi_03#7&33581e90&0&0000#{4d1e55b2-f16f-11cf-88cb-001111000030}"
h = ctypes.windll.kernel32.CreateFileW(path, 0xC0000000, 3, None, 3, 0x40000000, None)
print("handle", h, "err", ctypes.GetLastError())
assert h and h != 0xFFFFFFFFFFFFFFFF

def exchange(body64, label, getlen=65):
    buf = ctypes.create_string_buffer(65)
    buf.raw = bytes([0]) + bytes(body64[:64]).ljust(64, b"\x00")
    ok = hid.HidD_SetFeature(h, buf, 65)
    print(f"{label} SetFeature ok={ok} err={ctypes.GetLastError()}")
    time.sleep(0.035)
    # driver reloads request body into buffer before GetFeature
    buf2 = ctypes.create_string_buffer(65)
    buf2.raw = bytes([0]) + bytes(body64[:64]).ljust(64, b"\x00")
    ok2 = hid.HidD_GetFeature(h, buf2, getlen)
    print(f"{label} GetFeature({getlen}) ok={ok2} err={ctypes.GetLastError()}")
    print(f"{label} RX65: {' '.join(f'{b:02x}' for b in buf2.raw)}")
    return ok, ok2, buf2.raw

def pkt(b0,b1,extra=None):
    b = bytearray(64); b[0]=b0; b[1]=b1
    if extra:
        for off,v in extra.items(): b[off]=v
    return bytes(b)

exchange(pkt(0x04,0x18), "04/18")
exchange(pkt(0x04,0x02), "04/02")
exchange(pkt(0x04,0x13,{8:1}), "04/13+8=1")
ctypes.windll.kernel32.CloseHandle(h)
print("done")
