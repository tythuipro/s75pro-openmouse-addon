import ctypes, ctypes.wintypes as wt, time, sys
sys.path.insert(0, r"C:\Users\kyanmi\Desktop\S75pro in openmouse")
import importlib.util
spec = importlib.util.spec_from_file_location("smoke", r"C:\Users\kyanmi\Desktop\S75pro in openmouse\s75pro-test.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
kb = mod.S75Pro()
try:
    img = bytearray(512)
    img[:400] = b"\xff" * 400
    img[510], img[511] = 0xAA, 0x55
    kb.cmd(0x19, label="macro-begin")
    kb.cmd(0x15, count=len(img)//64, label="macro-hdr")
    for i in range(0, len(img), 64):
        kb.data(bytes(img[i:i+64]))
    kb.cmd(0x02, label="macro-end")
finally:
    kb.close()
print("empty macro table written")
