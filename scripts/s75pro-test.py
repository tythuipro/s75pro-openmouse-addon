#!/usr/bin/env python3
"""Minimal standalone live test for the AULA S75 Pro protocol (Windows, USB-C).

Syncs the TFT clock, lights only the Esc key red (per-key mode), holds it
for a few seconds, then restores Spectrum lighting. Uses only Win32
hid.dll (HidD_SetFeature / HidD_GetFeature) on the MI_03 configuration
collection (0xFF13:0x0001) of 0x0C45:0x800A. No firmware endpoints touched.

Reference: PROTOCOL_S75_PRO.md in this folder.
"""
import ctypes
import ctypes.wintypes as wt
import datetime
import time

hid = ctypes.WinDLL("hid.dll")
k32 = ctypes.windll.kernel32
k32.CreateFileW.restype = ctypes.c_void_p
k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p]
hid.HidD_SetFeature.restype = wt.BOOL
hid.HidD_SetFeature.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
hid.HidD_GetFeature.restype = wt.BOOL
hid.HidD_GetFeature.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
setup = ctypes.WinDLL("setupapi.dll")
setup.SetupDiGetClassDevsW.restype = ctypes.c_void_p
setup.SetupDiGetClassDevsW.argtypes = [ctypes.c_void_p, wt.LPCWSTR, wt.HWND, wt.DWORD]


class GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_uint32), ("Data2", ctypes.c_ushort),
                ("Data3", ctypes.c_ushort), ("Data4", ctypes.c_ubyte * 8)]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("InterfaceClassGuid", GUID),
                ("Flags", wt.DWORD), ("Reserved", ctypes.c_size_t)]


setup.SetupDiEnumDeviceInterfaces.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(GUID), wt.DWORD, ctypes.c_void_p]
setup.SetupDiGetDeviceInterfaceDetailW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, ctypes.c_void_p]


def find_config_path() -> str:
    guid = GUID(0x4D1E55B2, 0xF16F, 0x11CF, (ctypes.c_ubyte * 8)(0x88, 0xCB, 0x00, 0x11, 0x11, 0x00, 0x00, 0x30))
    devs = setup.SetupDiGetClassDevsW(ctypes.byref(guid), None, None, 0x02 | 0x10)
    i = 0
    while True:
        data = SP_DEVICE_INTERFACE_DATA()
        data.cbSize = ctypes.sizeof(data)
        if not setup.SetupDiEnumDeviceInterfaces(devs, None, ctypes.byref(guid), i, ctypes.byref(data)):
            break
        req = wt.DWORD(0)
        setup.SetupDiGetDeviceInterfaceDetailW(devs, ctypes.byref(data), None, 0, ctypes.byref(req), None)
        buf = ctypes.create_string_buffer(req.value)
        ctypes.cast(buf, ctypes.POINTER(wt.DWORD))[0] = 8
        if setup.SetupDiGetDeviceInterfaceDetailW(devs, ctypes.byref(data), buf, req.value, ctypes.byref(req), None):
            path = ctypes.string_at(buf, req.value)[4:].decode("utf-16le", errors="replace").rstrip("\x00")
            if "VID_0C45&PID_800A&MI_03" in path.upper():
                return path
        i += 1
    raise SystemExit("S75 Pro MI_03 configuration interface not found (USB-C plugged in?)")


class S75Pro:
    def __init__(self):
        self.h = k32.CreateFileW(find_config_path(), 0xC0000000, 3, None, 3, 0x40000000, None)
        if not self.h or self.h == 0xFFFFFFFFFFFFFFFF:
            raise SystemExit(f"CreateFile failed, error {ctypes.GetLastError()}")

    def close(self):
        k32.CloseHandle(self.h)

    def set_feature(self, body64: bytes) -> bool:
        buf = ctypes.create_string_buffer(65)
        buf.raw = b"\x00" + bytes(body64).ljust(64, b"\x00")
        return bool(hid.HidD_SetFeature(self.h, buf, 65))

    def get_feature(self, body64: bytes) -> bytes:
        time.sleep(0.035)
        buf = ctypes.create_string_buffer(65)
        buf.raw = b"\x00" + bytes(body64).ljust(64, b"\x00")
        hid.HidD_GetFeature(self.h, buf, 65)
        return buf.raw[1:65]

    def cmd(self, op: int, count=0, b2=0, label="") -> int:
        body = bytearray(64)
        body[0], body[1], body[2] = 0x04, op, b2
        body[8], body[9] = count & 0xFF, (count >> 8) & 0xFF
        time.sleep(0.035)
        ok = self.set_feature(bytes(body))
        ack = self.get_feature(bytes(body))[3]
        print(f"{label or f'04/{op:02x}'}: set={ok} ack=0x{ack:02x}")
        return ack

    def data(self, packet64: bytes) -> None:
        time.sleep(0.035)
        assert self.set_feature(packet64), "data SetFeature failed"

    def session(self, op: int, block: bytes, label: str, apply=True, b2=0) -> None:
        print(f"--- {label} ---")
        self.cmd(0x18, label=" begin")
        self.cmd(op, count=len(block) // 64, b2=b2, label=f" header 04/{op:02x}")
        for i in range(0, len(block), 64):
            self.data(block[i:i + 64])
        self.cmd(0x02, label=" end")
        if apply:
            self.cmd(0xF0, label=" apply")
        time.sleep(0.1)


def packet(payload: bytes) -> bytes:
    p = bytearray(64)
    p[:len(payload)] = payload
    p[62], p[63] = 0xAA, 0x55
    return bytes(p)


def main() -> None:
    kb = S75Pro()
    try:
        # 1) Sync the TFT clock (official packet form, slot 0).
        now = datetime.datetime.now()
        dow = (now.weekday() + 1) % 7  # Sunday=0
        clock = bytes([0x04, 0x01, 0x5A, now.year - 2000, now.month, now.day,
                       now.hour, now.minute, now.second, 0, dow])
        kb.session(0x28, packet(clock), "clock sync", apply=False)

        # 2) Per-key mode + Esc only, red.
        kb.session(0x13, packet(bytes([0x80, 0, 0, 0, 0, 0, 0, 0, 0, 5, 0, 0, 0, 0])),
                   "per-key mode on")
        block = bytearray(576)
        block[4:8] = bytes([1, 255, 0, 0])  # index 1 (Esc): R=255
        block[574], block[575] = 0xAA, 0x55
        kb.session(0x23, bytes(block), "per-key Esc = red")
        print("Esc should be red now; holding 3 s...")
        time.sleep(3)

        # 3) Restore Spectrum (mode 8, colourful, brightness 5, speed 3) as in the vendor profile.
        kb.session(0x13, packet(bytes([8, 255, 0, 0, 0, 0, 0, 0, 1, 5, 3, 0, 0, 0])),
                   "restore spectrum")
        print("done")
    finally:
        kb.close()


if __name__ == "__main__":
    main()
