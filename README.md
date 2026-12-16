# S75 Pro OpenMouse addon (personal build)

Adds AULA S75 Pro keyboard support to OpenMouse Desktop on Linux (CachyOS), based on the Windows-verified implementation. Personal use only — this private repo is not consumed by the public Flathub/upstream build. Public users get the feature only after upstream merge into `OpenMouse-Project/Desktop` and `OpenMouse-Project/keyboard-protocol`.

## Contents

| Path | What |
|---|---|
| `patches/keyboard-protocol.patch` | Codec + HID driver + registry wiring, applied to pinned keyboard-protocol base |
| `patches/desktop.patch` | Desktop bridge, Rust panel/TFT encoder, device art, supported-devices entry, packaging files |
| `assets/` | Black-variant device picture (`aula-s75-pro.png`), factory TFT animation (`s75pro-factory.gif`) |
| `packaging/` | Host udev rule (`99-aula-s75-pro.rules`) + Flatpak snippet |
| `scripts/install-cachyos.sh` | One-shot CachyOS installer (deps → udev → probe → clone pinned → apply → build → install) |
| `scripts/probe_hidraw.py` | Lists hidraw nodes for `0c45:800a`, names, permissions |
| `scripts/s75pro-test.py` | Standalone live smoke test (Windows-proven; clock + Esc red + restore) |
| `scripts/debug/` | Session debug scripts from protocol reverse-engineering: layout generators, HID probes, mode probes, TFT pace/upload, UI checks |
| `docs/PROTOCOL_S75_PRO.md` | Byte-level protocol spec with evidence labels |
| `BASES.md` | Pinned upstream base commits the patches apply to |
| `flatpak/README.md` | Flatpak build route details |
| `LINUX_AGENT_GUIDE.md` | Step-by-step guide for an agent on the CachyOS machine: probe → locate manifest → apply patches → Flatpak build → verify → commit fixes back |

Screenshots from the Windows session are intentionally excluded.

## Quickstart (CachyOS)

```bash
gh auth login            # private repo access
gh repo clone tythuipro/s75pro-openmouse-addon
cd s75pro-openmouse-addon
./scripts/install-cachyos.sh
```

The installer:

1. Installs build/runtime deps with pacman (skip with `SKIP_DEPS=1`).
2. Installs the udev rule to `/etc/udev/rules.d/` and reloads udev. Replug the keyboard afterwards. Note: the app's built-in "Fix permissions" rule is mouse-only and does not cover keyboard hidraw nodes — this extra rule is required.
3. Runs `scripts/probe_hidraw.py`. Expect three `0c45:800a` hidraw nodes (keyboard, config `FF13:0001`, screen `FF68:0061`), all writable. Fix permissions/replug if not.
4. Clones upstream `Desktop` + `keyboard-protocol` at pinned SHAs (see `BASES.md`) into `~/src/s75pro-addon-build/`, verifies SHAs, applies both patches.
5. Runs `npm run check` (keyboard-protocol), Desktop typecheck + JS bundle build.
6. Builds and installs per route below.

## Build routes

### Flatpak (preferred if you already run a Flatpak build)

The upstream Linux release is a tarball; no upstream Flatpak manifest exists in the Desktop repo. If your CachyOS install is a self-built Flatpak, point the installer at its manifest:

```bash
OPENMOUSE_FLATPAK_MANIFEST=/path/to/app.openmouse.desktop.yml ./scripts/install-cachyos.sh
```

Requirements on that manifest: `--device=all` in `finish-args` (see `packaging/flatpak-aula-s75pro-snippet.yml`), app module source points at the patched Desktop clone (`type: dir`, path `~/src/s75pro-addon-build/Desktop`). The installer aborts if `--device=all` is missing instead of editing YAML blindly. See `flatpak/README.md`.

### Native source build (fallback)

`cargo build --release` in the patched clone, binary installed to `~/.local/bin/` with a launcher that runs from the clone directory. Same app, no sandbox. Use this first if the Flatpak route fights you — debugging hidraw issues is easier outside the sandbox.

## Verification checklist (same as Windows session)

- [ ] App detects keyboard over USB-C, tile shows black-variant picture
- [ ] Lighting tab: pick effect, lights actually change; **Brightness must be > 0** (0 = all dark)
- [ ] Lighting Off = fully dark; On again restores previous effect
- [ ] Per-key colours board aligned (no overlaps), paint applies
- [ ] Keys tab layout aligned, remap + macro assign works
- [ ] Macro playback: press the assigned key on the physical keyboard
- [ ] Clock sync button
- [ ] TFT: upload image/animation (slow — minutes at ~137 ms/chunk), restore factory animation, preview animates
- [ ] Existing mice still detected (regression)

## Rollback

```bash
sudo rm /etc/udev/rules.d/99-aula-s75-pro.rules
sudo udevadm control --reload-rules && sudo udevadm trigger
rm -f ~/.local/bin/openmouse-gpui-s75 ~/.local/share/applications/app.openmouse.desktop.desktop
git -C ~/src/s75pro-addon-build/Desktop reset --hard f6f2acd92d2f1f1b7c565a76edf3dc8479dbd088
git -C ~/src/s75pro-addon-build/keyboard-protocol reset --hard 53c81135c3bf32118dfa739b72ca94e7d0987d1c
```

## Updating the patches

Patches are generated on Windows from the working trees of both repos at the pinned bases:

```powershell
# in each repo, after `git add -N` on new files:
git diff HEAD --binary > patches\<name>.patch
```

If upstream moves past the pinned SHAs, `git apply` may fail. Regenerate patches on the new base, bump `BASES.md` + installer SHAs, push.

## Known caveats

- Linux hidraw interface selection (picking config/screen nodes by usage page among three `0c45:800a` nodes) is untested — `probe_hidraw.py` output plus app logs are the first evidence. A small fix may need to flow back into `patches/desktop.patch`.
- 2.4 GHz receiver path is untested on Linux. USB-C first.
- TFT upload takes minutes by design (device ACK pace). App timeout raised to 1800 s.
- Installer script is first-run code on CachyOS; expect to iterate.
