import xml.etree.ElementTree as E
r = E.parse(r"C:\Program Files (x86)\S75Pro\layouts\rgb-keyboard.xml").getroot()
ks = r.findall(".//KeyItems/key")
for k in ks:
    left = int(k.get("rect_left")); width = int(k.get("rect_width"))
    x = (left - 97) / 37
    w = width / 37
    print(f'  {{ index: {k.get("key_index")}, x: {x:.2f}, w: {w:.2f} }},')
