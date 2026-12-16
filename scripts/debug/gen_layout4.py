import xml.etree.ElementTree as E, pathlib
r = E.parse(r"C:\Program Files (x86)\S75Pro\layouts\rgb-keyboard.xml").getroot()
ks = r.findall(".//KeyItems/key")
out = []
for k in ks:
    left = int(k.get("rect_left")); width = int(k.get("rect_width"))
    x = (left - 97) / 37
    w = width / 37
    out.append(f"  {{ index: {k.get('key_index')}, x: {x:.2f}, w: {w:.2f} }},")
pathlib.Path(r"C:\Users\kyanmi\AppData\Local\Temp\opencode\layout_xw.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
print("wrote", len(out))
