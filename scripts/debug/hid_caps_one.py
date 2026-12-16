import ctypes, ctypes.wintypes as wt, struct, sys
hid = ctypes.WinDLL("hid.dll")
ctypes.windll.kernel32.CreateFileW.restype = ctypes.c_void_p
ctypes.windll.kernel32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p]
hid.HidD_GetPreparsedData.restype = wt.BOOL
hid.HidD_GetPreparsedData.argtypes=[ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
paths = [
 r"\\?\hid#vid_0c45&pid_800a&mi_00#7&36d2f51&0&0000#{4d1e55b2-f16f-11cf-88cb-001111000030}\kbd",
 r"\\?\hid#vid_0c45&pid_800a&mi_02#7&f80e0ce&0&0000#{4d1e55b2-f16f-11cf-88cb-001111000030}",
 r"\\?\hid#vid_0c45&pid_800a&mi_03#7&33581e90&0&0000#{4d1e55b2-f16f-11cf-88cb-001111000030}",
]
for access in (0xC0000000, 0x80000000, 0):
    print(f"=== access={access:#x}")
    for p in paths:
        h = ctypes.windll.kernel32.CreateFileW(p, access, 3, None, 3, 0x40000000, None)
        err = ctypes.GetLastError()
        print(p.split('#')[1][:40], "handle=", h, "err=", err)
        if h and h != 0xFFFFFFFFFFFFFFFF:
            pre = ctypes.c_void_p(0)
            ok = hid.HidD_GetPreparsedData(h, ctypes.byref(pre))
            print("  preparsed ok=", ok, "err=", ctypes.GetLastError())
            if ok:
                raw = ctypes.create_string_buffer(256)
                hid.HidP_GetCaps.argtypes=[ctypes.c_void_p, ctypes.c_void_p]
                r = hid.HidP_GetCaps(pre.value, raw)
                up,us = struct.unpack_from("<HH", raw.raw, 0)
                print(f"  caps r={r:#x} Page={up:04X} Usage={us:04X} In={raw.raw[4]} Out={raw.raw[5]} Feat={raw.raw[6]} raw24={raw.raw[:24].hex()}")
            ctypes.windll.kernel32.CloseHandle(h)
