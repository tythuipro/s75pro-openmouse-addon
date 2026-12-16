import ctypes, ctypes.wintypes as wt, time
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
D=0.035
def setfeat(b64):
    buf = ctypes.create_string_buffer(65); buf.raw = b"\x00"+bytes(b64).ljust(64,b"\x00")
    return hid.HidD_SetFeature(h, buf, 65)
def getfeat(b64=None):
    time.sleep(D)
    buf = ctypes.create_string_buffer(65)
    if b64: buf.raw = b"\x00"+bytes(b64).ljust(64,b"\x00")
    hid.HidD_GetFeature(h, buf, 65)
    return buf.raw[1:65]
def cmd(op, count=0, label=""):
    b=bytearray(64); b[0]=4; b[1]=op; b[8]=count&0xff; b[9]=(count>>8)&0xff
    time.sleep(D); s=setfeat(bytes(b)); r=getfeat(bytes(b))
    print(f"{label} 04/{op:02x} c={count}: set={s} ack={r[3]:02x}", flush=True)
    return r[3]
def read_f5_esc():
    req=bytearray(64); req[0]=4; req[1]=0xF5; req[8]=9
    time.sleep(D); setfeat(bytes(req)); time.sleep(0.005)
    buf=ctypes.create_string_buffer(65); buf.raw=b"\x00"+bytes(req)
    k32.DeviceIoControl(h,0xB0192,buf,65,buf,65,ctypes.byref(wt.DWORD(0)),None)
    st=bytearray()
    for i in range(9):
        time.sleep(0.003)
        b2=ctypes.create_string_buffer(65)
        k32.DeviceIoControl(h,0xB0192,b2,65,b2,65,ctypes.byref(wt.DWORD(0)),None)
        st+=b2.raw[1:65]
    time.sleep(D); setfeat(bytes(bytearray([4,2]+[0]*62)))
    return (st[5],st[6],st[7])  # idx1 entry bytes R,G,B at offset4+1..

for count,total in ((8,512),(3,192)):
    blk=bytearray(total); blk[0:4]=bytes([1,255,0,0])
    cmd(0x20, count=count, label=f"live hdr count={count}")
    ok=0
    for i in range(0,total,64):
        time.sleep(0.005); ok+= 1 if setfeat(bytes(blk[i:i+64])) else 0
    print(f" live stream {ok} pkts sent", flush=True)
    e=read_f5_esc()
    print(f" F5 immediately after: Esc RGB={e}", flush=True)
    cmd(0x02, label="live end")
    time.sleep(0.2)

# restore spectrum
p=bytearray(64); p[0]=8; p[1]=255; p[8]=1; p[9]=5; p[10]=3; p[62]=0xAA; p[63]=0x55
cmd(0x18,label="restore begin"); cmd(0x13,count=1,label="restore hdr")
time.sleep(D); setfeat(bytes(p)); cmd(0x02,label="restore end"); cmd(0xF0,label="restore apply")
time.sleep(0.3)
print("F5 after restore Esc:", read_f5_esc(), flush=True)
k32.CloseHandle(h)
print("done")
