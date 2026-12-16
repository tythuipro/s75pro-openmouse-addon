import pathlib, re
t = pathlib.Path(r"C:\Program Files (x86)\S75Pro\language\1033.lan").read_text(encoding="utf-16")
for line in t.splitlines():
    if "=" not in line:
        continue
    k, v = line.split("=", 1)
    if re.search(r"static|breath|spectrum|rolling|scroll|ripple|wave|surge|shuttle|tilt|pulse|flow|explode|launch|glitter|flutter|colourful|colorful|single|outward|rotat", v, re.I):
        print(k.strip(), "=", v.strip())
