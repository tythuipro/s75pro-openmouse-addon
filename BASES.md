# Pinned base commits

Patches in `patches/` apply to these exact upstream commits. Clone at these SHAs before applying; the installer verifies HEAD matches and aborts on mismatch.

| Repo | Remote | SHA |
|---|---|---|
| keyboard-protocol | https://github.com/OpenMouse-Project/keyboard-protocol.git | `53c81135c3bf32118dfa739b72ca94e7d0987d1c` |
| Desktop | https://github.com/OpenMouse-Project/Desktop.git | `f6f2acd92d2f1f1b7c565a76edf3dc8479dbd088` |

Manual apply:

```bash
git clone https://github.com/OpenMouse-Project/keyboard-protocol.git
git -C keyboard-protocol checkout 53c81135c3bf32118dfa739b72ca94e7d0987d1c
git -C keyboard-protocol apply ../s75pro-openmouse-addon/patches/keyboard-protocol.patch

git clone https://github.com/OpenMouse-Project/Desktop.git
git -C Desktop checkout f6f2acd92d2f1f1b7c565a76edf3dc8479dbd088
git -C Desktop apply ../s75pro-openmouse-addon/patches/desktop.patch
```

Desktop references keyboard-protocol as a sibling checkout (`file:../keyboard-protocol`), so keep the two clones side by side in one parent directory.
