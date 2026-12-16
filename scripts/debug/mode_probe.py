import ctypes, ctypes.wintypes as wt, time, sys, importlib.util
spec = importlib.util.spec_from_file_location("smoke", r"C:\Users\kyanmi\Desktop\S75pro in openmouse\s75pro-test.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
hid = ctypes.WinDLL("hid.dll"); k32 = ctypes.windll.kernel32
k32.DeviceIoControl.restype = wt.BOOL
k32.DeviceIoControl.argtypes=[ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
kb = mod.S75Pro()
def read_f5(h):
    req=bytearray(64); req[0]=4; req[1]=0xF5; req[8]=9
    time.sleep(0.035); kb.set_feature(bytes(req)); time.sleep(0.005)
    buf=ctypes.create_string_buffer(65); buf.raw=b"\x00"+bytes(req)
    k32.DeviceIoControl(h,0xB0192,buf,65,buf,65,ctypes.byref(wt.DWORD(0)),None)
    st=bytearray()
    for i in range(9):
        time.sleep(0.003)
        b2=ctypes.create_string_buffer(65)
        k32.DeviceIoControl(h,0xB0192,b2,65,b2,65,ctypes.byref(wt.DWORD(0)),None)
        st+=b2.raw[1:65]
    time.sleep(0.035); kb.set_feature(bytes(bytearray([4,2]+[0]*62)))
    lit=[]
    for idx in range(1,128):
        o=idx*4
        if o+3<len(st) and st[o]==idx and (st[o+1] or st[o+2] or st[o+3]):
            lit.append((idx,st[o+1],st[o+2],st[o+3]))
    return lit
def set_mode(m, colorful=0):
    p=bytearray(64); p[0]=m; p[1]=255; p[2]=0; p[3]=0; p[8]=colorful; p[9]=5; p[10]=3; p[62]=0xAA; p[63]=0x55
    kb.cmd(0x18,label=" begin"); kb.cmd(0x13,count=1,label=f" mode{m} hdr")
    kb.data(bytes(p)); kb.cmd(0x02,label=" end"); kb.cmd(0xF0,label=" apply")
    time.sleep(0.4)
try:
    for m in [0,1,2,6,7,8,19]:
        set_mode(m)
        a=read_f5(kb.h); time.sleep(1.2); b=read_f5(kb.h)
        def summ(x):
            if not x: return "all-dark"
            cols=set((r,g,bb) for _,r,g,bb in x)
            return f"lit={len(x)} colors={sorted(cols)[:4]}{'...' if len(cols)>4 else ''} first={x[0]}"
        print(f"mode{m}: snap1[{summ(a)}] snap2[{summ(b)}]", flush=True)
    # restore spectrum colourful
    set_mode(8, colorful=1)
    print("restored spectrum")
finally:
    kb.close()
