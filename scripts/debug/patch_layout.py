import re, pathlib
xw = {}
for line in pathlib.Path(r"C:\Users\kyanmi\AppData\Local\Temp\opencode\layout_xw.txt").read_text(encoding="utf-8").splitlines():
    m = re.search(r"index: (\d+), x: ([\d.]+), w: ([\d.]+)", line)
    if m:
        xw[int(m.group(1))] = (m.group(2), m.group(3))
p = pathlib.Path(r"C:\Users\kyanmi\Desktop\S75pro in openmouse\keyboard-protocol\src\aula-s75pro\index.ts")
t = p.read_text(encoding="utf-8")

def repl(m):
    idx = int(m.group(1))
    x, w = xw[idx]
    return m.group(0).replace('hidUsage:', f'x: {x}, w: {w}, hidUsage:')

t2 = re.sub(r"\{ index: (\d+), label:.*?hidUsage:", lambda m: m.group(0)[:-len("hidUsage:")] + f"x: {xw[int(m.group(1))][0]}, w: {xw[int(m.group(1))][1]}, hidUsage:", t, flags=re.S)
assert t2 != t
assert t2.count("x: ") >= 80, t2.count("x: ")
p.write_text(t2, encoding="utf-8")
print("patched", t2.count("x: "))
