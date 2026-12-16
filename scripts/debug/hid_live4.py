import ctypes, ctypes.wintypes as wt, time, sys
hid = ctypes.WinDLL("hid.dll")
k32 = ctypes.windll.kernel32
k32.CreateFileW.restype = ctypes.c_void_p
k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p]
hid.HidD_SetFeature.restype = wt.BOOL
hid.HidD_SetFeature.argtypes=[ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
hid.HidD_GetFeature.restype = wt.BOOL
hid.HidD_GetFeature.argtypes=[ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
k32.DeviceIoControl.restype = wt.BOOL
k32.DeviceIoControl.argtypes=[ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
path = r"\\?\hid#vid_0c45&pid_800a&mi_03#7&33581e90&0&0000#{4d1e55b2-f16f-11cf-88cb-001111000030}"
h = k32.CreateFileW(path, 0xC0000000, 3, None, 3, 0x40000000, None)
assert h and h != 0xFFFFFFFFFFFFFFFF, ctypes.GetLastError()

def setfeat(b64):
    buf = ctypes.create_string_buffer(65); buf.raw = b"\x00"+bytes(b64).ljust(64,b"\x00")
    return hid.HidD_SetFeature(h, buf, 65)
def getfeat(b64=None):
    buf = ctypes.create_string_buffer(65)
    if b64: buf.raw = b"\x00"+bytes(b64).ljust(64,b"\x00")
    ok = hid.HidD_GetFeature(h, buf, 65)
    return ok, buf.raw[1:65]
def cmd(op, count=0, b2=0, label=""):
    b = bytearray(64); b[0]=0x04; b[1]=op; b[2]=b2; b[8]=count&0xff; b[9]=(count>>8)&0xff
    time.sleep(0.035)
    ok1 = setfeat(bytes(b))
    ok2, resp = getfeat(bytes(b))
    print(f"{label or f'04/{op:02x}'}: set={ok1} get={ok2} ack_byte3={resp[3]:02x} resp[:12]={' '.join(f'{x:02x}' for x in resp[:12])}", flush=True)
    return resp
def data(p):
    time.sleep(0.035)
    return setfeat(bytes(p))

def lighting(mode, r,g,b, rainbow, bright, speed, direction, trailer):
    p = bytearray(64)
    p[0]=mode; p[1]=r; p[2]=g; p[3]=b; p[8]=1 if rainbow else 0; p[9]=bright; p[10]=speed; p[11]=direction
    if trailer=="62": p[62]=0xAA; p[63]=0x55
    elif trailer=="14": p[14]=0xAA; p[15]=0x55
    elif trailer=="both": p[14]=0xAA; p[15]=0x55; p[62]=0xAA; p[63]=0x55
    return bytes(p)

def write_light(payload, label):
    print(f"--- {label} ---", flush=True)
    cmd(0x18, label="begin 04/18")
    cmd(0x13, count=1, label="hdr 04/13 count1")
    print("data set:", data(payload), flush=True)
    cmd(0x02, label="end 04/02")
    cmd(0xF0, label="apply 04/f0")
    time.sleep(0.1)

def read_f5(count=9):
    req = bytearray(64); req[0]=0x04; req[1]=0xF5; req[8]=count
    setfeat(bytes(req)); time.sleep(0.005)
    buf = ctypes.create_string_buffer(65); buf.raw=b"\x00"+bytes(req)
    n=wt.DWORD(0); k32.DeviceIoControl(h, 0xB0192, buf, 65, buf, 65, ctypes.byref(n), None)
    stream=bytearray()
    for i in range(count):
        time.sleep(0.003)
        b2 = ctypes.create_string_buffer(65)
        k32.DeviceIoControl(h, 0xB0192, b2, 65, b2, 65, ctypes.byref(wt.DWORD(0)), None)
        stream += b2.raw[1:65]
    time.sleep(0.035); setfeat(bytes(bytearray([4,2]+[0]*62)))
    entries=[]
    for idx in range(1,128):
        o=idx*4
        if o+3 < len(stream) and stream[o]==idx:
            entries.append((idx, stream[o+1], stream[o+2], stream[o+3]))
    print(f"F5 count={count}: {len(entries)} indexed entries; first 12: {entries[:12]}", flush=True)
    return entries

variant = sys.argv[1] if len(sys.argv)>1 else "62"
print("variant trailer:", variant, flush=True)
write_light(lighting(1, 255,0,0, False, 5,3,0, variant), f"STATIC RED trailer@{variant}")
time.sleep(0.3)
read_f5(9)
# restore DB state: mode8 spectrum colorful=1 bright5 speed3 color red(255,0,0)
write_light(lighting(8, 255,0,0, True, 5,3,0, variant), "RESTORE spectrum")
time.sleep(0.3)
read_f5(9)
k32.CloseHandle(h)
print("done")
