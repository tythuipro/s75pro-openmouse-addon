import pathlib, re
t = pathlib.Path(r"C:\Program Files (x86)\S75Pro\language\1033.lan").read_text(encoding="utf-16")
lines = t.splitlines()
cur = None
for line in lines:
    m = re.match(r"\[(.+)\]", line)
    if m:
        cur = m.group(1)
        continue
    if "=" in line:
        k, v = line.split("=", 1)
        if cur and "LIGHT" in cur.upper() or (cur and "MODE" in cur.upper()):
            print(cur, k, "=", v)
