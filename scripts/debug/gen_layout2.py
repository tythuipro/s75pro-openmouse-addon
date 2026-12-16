import xml.etree.ElementTree as E, sys
r = E.parse(r"C:\Program Files (x86)\S75Pro\layouts\rgb-keyboard.xml").getroot()
ks = r.findall(".//KeyItems/key")
lines = []
for k in ks:
    row, col = k.get("row_col").split("#")
    label = k.get("name").replace('"', "'")
    lines.append(f'  {{ index: {k.get("key_index")}, label: "{label}", hidUsage: {k.get("code")}, row: {row}, col: {col} }},')
open(r"C:\Users\kyanmi\AppData\Local\Temp\opencode\layout_snippet.txt", "w", encoding="utf-8").write("\n".join(lines) + "\n")
print(f"wrote {len(lines)} entries")
