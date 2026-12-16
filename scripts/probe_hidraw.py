#!/usr/bin/env python3
"""Enumerate hidraw nodes for the AULA S75 Pro (0c45:800a).

Prints node, VID:PID, product name and read/write access for every
hidraw device on Linux. Healthy USB-C setup: three 0c45:800a nodes
(keyboard, config FF13:0001, screen FF68:0061), all rw for your user
after installing packaging/99-aula-s75-pro.rules and replugging.

Usage: python3 probe_hidraw.py [--vid 0c45] [--pid 800a]
Exit 0 if at least one matching writable node exists, else 1.
"""
import argparse
import os
import subprocess
import sys


def read_uevent(path):
    fields = {}
    try:
        with open(path) as fh:
            for line in fh:
                if "=" in line:
                    key, _, value = line.strip().partition("=")
                    fields[key] = value
    except OSError:
        pass
    return fields


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vid", default="0c45")
    parser.add_argument("--pid", default="800a")
    args = parser.parse_args()
    want = f"{int(args.vid, 16):04x}:{int(args.pid, 16):04x}"

    try:
        out = subprocess.run(
            ["lsusb", "-d", f"{args.vid}:{args.pid}"],
            capture_output=True, text=True, timeout=10,
        )
        if out.stdout.strip():
            print("lsusb:", out.stdout.strip())
    except (OSError, subprocess.TimeoutExpired):
        pass

    base = "/sys/class/hidraw"
    if not os.path.isdir(base):
        print(f"No {base} on this system (not Linux?).", file=sys.stderr)
        return 1

    found = 0
    writable = 0
    for name in sorted(os.listdir(base), key=lambda n: int(n.replace("hidraw", "") or 0)):
        uevent = read_uevent(os.path.join(base, name, "device", "uevent"))
        hid_id = uevent.get("HID_ID", "")
        parts = hid_id.split(":")
        if len(parts) != 3:
            continue
        vid_pid = f"{int(parts[1], 16):04x}:{int(parts[2], 16):04x}"
        if vid_pid != want:
            continue
        dev = f"/dev/{name}"
        r_ok = os.access(dev, os.R_OK)
        w_ok = os.access(dev, os.W_OK)
        found += 1
        writable += 1 if (r_ok and w_ok) else 0
        print(
            f"{dev}: {vid_pid} name={uevent.get('HID_NAME', '?')!r} "
            f"r={r_ok} w={w_ok} phys={uevent.get('HID_PHYS', '?')!r}"
        )

    if found == 0:
        print(f"No hidraw node for {want}. Plug the keyboard in via USB-C; "
              "check `lsusb` and `dmesg | tail`.")
        return 1
    if writable == 0:
        print("Nodes exist but are not writable. Install the udev rule:")
        print("  sudo install -m 644 packaging/99-aula-s75-pro.rules /etc/udev/rules.d/")
        print("  sudo udevadm control --reload-rules && sudo udevadm trigger  # then replug")
        return 1
    print(f"OK: {writable}/{found} node(s) for {want} writable.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
