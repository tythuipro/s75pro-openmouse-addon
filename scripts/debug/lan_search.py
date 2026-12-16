import pathlib, re
for name in ("1033.lan",):
    t = pathlib.Path(rf"C:\Program Files (x86)\S75Pro\language\{name}").read_text(encoding="utf-16")
    for line in t.splitlines():
        if re.search(r"reset|factory|default", line, re.I):
            print(line)
