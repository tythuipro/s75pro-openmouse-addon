import xml.etree.ElementTree as E
r = E.parse(r"C:\Program Files (x86)\S75Pro\layouts\rgb-keyboard.xml").getroot()
ks = r.findall(".//KeyItems/key")
for k in ks:
    row, col = k.get("row_col").split("#")
    code = k.get("code")
    print(f'  {{ index: {k.get("key_index")}, label: "{k.get("name")}", hidUsage: {code}, row: {row}, col: {col} }},')
print("count:", len(ks), file=__import__("sys").stderr)
