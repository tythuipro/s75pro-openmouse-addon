import pathlib
p = pathlib.Path(r"C:\Users\kyanmi\Desktop\S75pro in openmouse\Desktop\public\supported-devices.json")
text = p.read_text(encoding="utf-8")
lines = text.split("\n")
idx = next(i for i, l in enumerate(lines) if '"brand":"Keychron"' in l.replace(" ", ""))
print("first Keychron line:", idx, lines[idx])
entry = '    {"type":"keyboard","brand":"AULA","model":"S75 Pro","status":"supported"},'
lines.insert(idx, entry)
p.write_text("\n".join(lines), encoding="utf-8")
print("inserted")
