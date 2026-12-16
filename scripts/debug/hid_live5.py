import ctypes, ctypes.wintypes as wt, time, sys, datetime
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
DELAY=0.035
def setfeat(b64):
    buf = ctypes.create_string_buffer(65); buf.raw = b"\x00"+bytes(b64).ljust(64,b"\x00")
    return hid.HidD_SetFeature(h, buf, 65)
def getfeat(b64=None):
    time.sleep(DELAY)
    buf = ctypes.create_string_buffer(65)
    if b64: buf.raw = b"\x00"+bytes(b64).ljust(64,b"\x00")
    ok = hid.HidD_GetFeature(h, buf, 65)
    return ok, buf.raw[1:65]
def cmd(op, count=0, b2=0, label="", readback=True):
    b = bytearray(64); b[0]=0x04; b[1]=op; b[2]=b2; b[8]=count&0xff; b[9]=(count>>8)&0xff
    time.sleep(DELAY)
    ok1 = setfeat(bytes(b))
    ack=None
    if readback:
        _, resp = getfeat(bytes(b)); ack=resp[3]
    print(f"{label or f'04/{op:02x}'}: set={ok1} ack={ack if ack is None else format(ack,'02x')}", flush=True)
    return ack
def stream(data, label="stream"):
    n=0
    for i in range(0, len(data), 64):
        time.sleep(DELAY)
        n += 1 if setfeat(data[i:i+64]) else 0
    print(f"{label}: {n} packets ok", flush=True)
def session(op, payloads, label, apply=True, b2=0):
    print(f"--- {label} ---", flush=True)
    cmd(0x18, label=" begin")
    cmd(op, count=len(payloads), b2=b2, label=f" hdr 04/{op:02x} count={len(payloads)} b2={b2}")
    for p in payloads: stream(p, " data")
    cmd(0x02, label=" end")
    if apply: cmd(0xF0, label=" apply")
    time.sleep(0.1)
def datapkt(payload64):
    return bytes(payload64)
def trail62(p):
    p=bytearray(p); p[62]=0xAA; p[63]=0x55; return bytes(p)

# --- settings: winLock on then off (official 4141a0 form) ---
def settings_pkt(win,altf4,alttab,fn,sleep,resp):
    p=bytearray(64); p[0]=0; p[1]=1; p[2]=win; p[3]=altf4; p[4]=alttab; p[5]=fn; p[6]=sleep; p[8]=resp
    p[62]=0xAA; p[63]=0x55; return bytes(p)
session(0x17, [settings_pkt(1,0,0,0,0,2)], "settings winLock=1 resp2", apply=False, b2=1)
session(0x17, [settings_pkt(0,0,0,0,0,2)], "settings RESTORE winLock=0", apply=False, b2=1)

# --- clock: official form [04,28 count1 via 18/28/data/02] data=[04,01,5A,...] ---
now = datetime.datetime.now()
def clock_data(first2):
    p=bytearray(64); p[0],p[1]=first2; p[2]=0x5A; p[3]=now.year-2000; p[4]=now.month; p[5]=now.day
    p[6]=now.hour; p[7]=now.minute; p[8]=now.second; p[9]=0; p[10]=(now.weekday()+1)%7
    p[62]=0xAA; p[63]=0x55; return bytes(p)
session(0x28, [clock_data((4,1))], "clock OFFICIAL form [04,01,5A..]", apply=False)
session(0x28, [clock_data((0,1))], "clock COMMUNITY form [00,01,5A..]", apply=False)

# --- keymap: Esc(idx1) -> A (key action [02,00,04,00]), then restore all-default block ---
def keymap_block(esc_action=None):
    b=bytearray(576)
    if esc_action: b[4:8]=bytes(esc_action)
    b[574]=0xAA; b[575]=0x55; return bytes(b)
chunks=[keymap_block([2,0,4,0])[i*64:(i+1)*64] for i in range(9)]
session(0x11, chunks, "keymap base Esc->A")
chunks=[keymap_block(None)[i*64:(i+1)*64] for i in range(9)]
session(0x11, chunks, "keymap RESTORE defaults")

k32.CloseHandle(h)
print("done")
