# Pinned base commits

Patches in `patches/` apply to these exact upstream commits. Clone at these SHAs before applying; the installer verifies HEAD matches and aborts on mismatch.

| Repo | Remote | SHA |
|---|---|---|
| keyboard-protocol | https://github.com/OpenMouse-Project/keyboard-protocol.git | `53c81135c3bf32118dfa739b72ca94e7d0987d1c` |
| Desktop | https://github.com/OpenMouse-Project/Desktop.git | `f6f2acd92d2f1f1b7c565a76edf3dc8479dbd088` |
| mouse-protocol | https://github.com/OpenMouse-Project/mouse-protocol.git | `6c8196dedfa5a3ee5a280832bd87f9f74378f29f` (v0.85.1) |

Manual apply:

```bash
git clone https://github.com/OpenMouse-Project/keyboard-protocol.git
git -C keyboard-protocol checkout 53c81135c3bf32118dfa739b72ca94e7d0987d1c
git -C keyboard-protocol apply ../s75pro-openmouse-addon/patches/keyboard-protocol.patch

git clone https://github.com/OpenMouse-Project/Desktop.git
git -C Desktop checkout f6f2acd92d2f1f1b7c565a76edf3dc8479dbd088
git -C Desktop apply ../s75pro-openmouse-addon/patches/desktop.patch

git clone https://github.com/OpenMouse-Project/mouse-protocol.git
git -C mouse-protocol checkout 6c8196dedfa5a3ee5a280832bd87f9f74378f29f
git -C mouse-protocol apply ../s75pro-openmouse-addon/patches/mouse-protocol.patch
```

Desktop references keyboard-protocol and mouse-protocol as sibling checkouts (`file:../keyboard-protocol`, `file:../mouse-protocol`), so keep all three clones side by side in one parent directory. The mouse-protocol base is the v0.85.1 tag Desktop's lockfile pins as `@openmouse/protocol` 0.85.1.
