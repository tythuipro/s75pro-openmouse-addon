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
DELAY=0.035
def setfeat(b64):
    buf = ctypes.create_string_buffer(65); buf.raw = b"\x00"+bytes(b64).ljust(64,b"\x00")
    return hid.HidD_SetFeature(h, buf, 65)
def getfeat(b64=None):
    time.sleep(DELAY)
    buf = ctypes.create_string_buffer(65)
    if b64: buf.raw = b"\x00"+bytes(b64).ljust(64,b"\x00")
    ok = hid.HidD_GetFeature(h, buf, 65)
    return buf.raw[1:65]
def cmd(op, count=0, b2=0, label=""):
    b = bytearray(64); b[0]=0x04; b[1]=op; b[2]=b2; b[8]=count&0xff; b[9]=(count>>8)&0xff
    time.sleep(DELAY); s=setfeat(bytes(b)); resp=getfeat(bytes(b))
    print(f"{label or f'04/{op:02x}'}: set={s} ack={resp[3]:02x}", flush=True)
    return resp[3]
def stream(data):
    n=0
    for i in range(0,len(data),64):
        time.sleep(DELAY); n+= 1 if setfeat(data[i:i+64]) else 0
    return n
def session(op, databytes, label, apply=True, b2=0, begin=True):
    print(f"--- {label} ---", flush=True)
    if begin: cmd(0x18, label=" begin")
    cmd(op, count=len(databytes)//64, b2=b2, label=f" hdr 04/{op:02x} count={len(databytes)//64}")
    print(" data packets ok:", stream(databytes), flush=True)
    cmd(0x02, label=" end")
    if apply: cmd(0xF0, label=" apply")
    time.sleep(0.1)
def read_f5(count=9):
    req=bytearray(64); req[0]=4; req[1]=0xF5; req[8]=count
    time.sleep(DELAY); setfeat(bytes(req)); time.sleep(0.005)
    buf=ctypes.create_string_buffer(65); buf.raw=b"\x00"+bytes(req)
    k32.DeviceIoControl(h,0xB0192,buf,65,buf,65,ctypes.byref(wt.DWORD(0)),None)
    st=bytearray()
    for i in range(count):
        time.sleep(0.003)
        b2=ctypes.create_string_buffer(65)
        k32.DeviceIoControl(h,0xB0192,b2,65,b2,65,ctypes.byref(wt.DWORD(0)),None)
        st+=b2.raw[1:65]
    time.sleep(DELAY); setfeat(bytes(bytearray([4,2]+[0]*62)))
    ent={}
    for idx in range(1,128):
        o=idx*4
        if o+3<len(st) and st[o]==idx: ent[idx]=(st[o+1],st[o+2],st[o+3])
    print(f"F5 c{count}: idx1={ent.get(1)} idx2={ent.get(2)} idx84={ent.get(84)} nonzero={sum(1 for v in ent.values() if v!=(0,0,0))}", flush=True)
    return ent
def datatrailer(p):
    p=bytearray(64); p[62]=0xAA; p[63]=0x55; return bytes(p)
def perkey_mode(bright=5):
    p=bytearray(64); p[0]=0x80; p[9]=bright; p[62]=0xAA; p[63]=0x55; return bytes(p)
def lighting_spectrum():
    p=bytearray(64); p[0]=8; p[1]=255; p[8]=1; p[9]=5; p[10]=3; p[62]=0xAA; p[63]=0x55; return bytes(p)

# A) community form: mode 0x80 then 04/23 count9 576-byte RGB block, Esc=green only
session(0x13, perkey_mode(), "perkey mode 0x80 (community hdr)", apply=True)
blk=bytearray(576); blk[4:8]=bytes([1,0,255,0]); blk[574]=0xAA; blk[575]=0x55
session(0x23, bytes(blk), "perkey COMMUNITY 576 count9 Esc=green")
time.sleep(0.3); read_f5(9)

# B) official USB form: 04/23 count3 192-byte mask, byte[1]=0xFF only
blk2=bytearray(192); blk2[1]=0xFF; blk2[190]=0xAA; blk2[191]=0x55
session(0x23, bytes(blk2), "perkey OFFICIAL-USB 192 count3 mask Esc only")
time.sleep(0.3); read_f5(9); read_f5(3)

# C) macro write: one macro [down A, delay50, up A], then empty table restore
def macro_image(macros):
    # macros: list of step lists
    buf=bytearray(0xe00)
    for i in range(100): buf[i*4:i*4+4]=b"\xff\xff\xff\xff"
    off=400
    for i,steps in enumerate(macros):
        buf[i*4]=off&0xff; buf[i*4+1]=(off>>8)&0xff; buf[i*4+2]=0; buf[i*4+3]=0
        buf[off]=len(steps)&0xff; buf[off+1]=(len(steps)>>8)&0xff
        for j,st in enumerate(steps):
            buf[off+8+j*4:off+12+j*4]=bytes(st)
        off += 8+len(steps)*4
    length=off
    packets=(length//64)+(1 if length%64==0 else 2)
    out=bytearray(buf[:packets*64]); out[-2]=0xAA; out[-1]=0x55
    return bytes(out)
img=macro_image([[0,0,4,0xB0],[50,0,0,0x50],[0,0,4,0x30]])
print(f"--- macro write {len(img)} bytes {len(img)//64} pkts ---", flush=True)
cmd(0x19, label=" macro-begin 04/19", readback=True) if False else cmd(0x19, label=" macro-begin 04/19")
cmd(0x15, count=len(img)//64, label=f" macro-hdr 04/15 count={len(img)//64}")
print(" macro data ok:", stream(img), flush=True)
time.sleep(0.03)
cmd(0x02, label=" macro-end")
time.sleep(0.1)
img0=macro_image([])
print(f"--- macro RESTORE empty {len(img0)} bytes ---", flush=True)
cmd(0x19, label=" macro-begin")
cmd(0x15, count=len(img0)//64, label=" macro-hdr")
print(" macro data ok:", stream(img0), flush=True)
time.sleep(0.03)
cmd(0x02, label=" macro-end")
time.sleep(0.1)

# restore spectrum lighting
session(0x13, lighting_spectrum(), "RESTORE spectrum lighting")
time.sleep(0.3); read_f5(9)
k32.CloseHandle(h)
print("done")
