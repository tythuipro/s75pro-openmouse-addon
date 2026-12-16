import ctypes, ctypes.wintypes as wt, time, sys, importlib.util
from PIL import Image
spec = importlib.util.spec_from_file_location("smoke", r"C:\Users\kyanmi\Desktop\S75pro in openmouse\s75pro-test.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
k32 = ctypes.windll.kernel32
k32.CreateFileW.restype = ctypes.c_void_p
k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p]
k32.WriteFile.restype = wt.BOOL
k32.ReadFile.restype = wt.BOOL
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
print("MI_02:", path, flush=True)
h = k32.CreateFileW(path, 0xC0000000, 3, None, 3, 0x40000000, None)
assert h and h != 0xFFFFFFFFFFFFFFFF, ctypes.GetLastError()

# Build image from factory GIF
src = Image.open(r"C:\Program Files (x86)\S75Pro\gif\S75Pro\0.gif")
W,H = 135,240
frames=[]; delays=[]
try:
    while True:
        frame = src.convert("RGBA")
        # center-crop to 135:240 aspect then resize
        fw,fh = frame.size
        target_ratio = W/H; ratio = fw/fh
        if ratio > target_ratio:
            cw=int(fh*target_ratio); x0=(fw-cw)//2; box=(x0,0,x0+cw,fh)
        else:
            ch=int(fw/target_ratio); y0=(fh-ch)//2; box=(0,y0,fw,y0+ch)
        fr = frame.crop(box).resize((W,H), Image.BILINEAR).convert("RGB")
        px = fr.tobytes()
        out=bytearray(W*H*2)
        for pi in range(W*H):
            r,g,b = px[pi*3],px[pi*3+1],px[pi*3+2]
            v=((r&0xf8)<<8)|((g&0xfc)<<3)|(b>>3)
            out[pi*2]=v&0xff; out[pi*2+1]=(v>>8)&0xff
        frames.append(bytes(out))
        dur = src.info.get("duration", 100) or 100
        delays.append(max(1,min(255,round(dur/2))))
        src.seek(src.tell()+1)
except EOFError:
    pass
print(f"frames={len(frames)} delays[:5]={delays[:5]}", flush=True)
total = 256 + len(frames)*W*H*2
chunks = (total + 4095)//4096
image = bytearray(b"\xff"*chunks*4096)
image[0]=len(frames)
for i,(f,dl) in enumerate(zip(frames,delays)):
    image[1+i]=dl
    image[256+i*W*H*2:256+(i+1)*W*H*2]=f
print(f"image bytes={len(image)} chunks={chunks}", flush=True)

class OVERLAPPED(ctypes.Structure):
    _fields_=[("Internal",ctypes.c_size_t),("InternalHigh",ctypes.c_size_t),("Offset",wt.DWORD),("OffsetHigh",wt.DWORD),("hEvent",wt.HANDLE)]
evt = k32.CreateEventW(None, 0, 0, None)
kb = mod.S75Pro()
t0=time.time()
try:
    kb.cmd(0x18, label="begin")
    kb.cmd(0x72, count=chunks, b2=1, label="screen hdr")
    for ci in range(chunks):
        chunk = bytes([0]) + bytes(image[ci*4096:(ci+1)*4096])
        ov=OVERLAPPED(); ov.hEvent=evt
        written=wt.DWORD(0)
        ok=k32.WriteFile(h, chunk, len(chunk), ctypes.byref(written), ctypes.byref(ov))
        if not ok and ctypes.GetLastError()==997:
            k32.WaitForSingleObject(evt, 2000)
        ov2=OVERLAPPED(); ov2.hEvent=evt
        rbuf=ctypes.create_string_buffer(4097); readn=wt.DWORD(0)
        k32.ResetEvent(evt)
        k32.ReadFile(h, rbuf, 4097, ctypes.byref(readn), ctypes.byref(ov2))
        rc=k32.WaitForSingleObject(evt, 300)
        if rc==0:
            k32.GetOverlappedResult(h, ctypes.byref(ov2), ctypes.byref(readn), 0)
        if ci % 200 == 0:
            print(f"chunk {ci}/{chunks} elapsed={time.time()-t0:.0f}s ack={rc==0} bytes={readn.value}", flush=True)
    print(f"all chunks sent elapsed={time.time()-t0:.0f}s", flush=True)
    kb.cmd(0x02, label="end")
finally:
    kb.close()
print("FACTORY UPLOAD DONE", flush=True)
