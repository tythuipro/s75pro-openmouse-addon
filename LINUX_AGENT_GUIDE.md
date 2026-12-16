# Linux agent guide: implement S75 Pro support into the Flatpak app (CachyOS)

This file is for an AI agent (or a human following steps mechanically) running **on the CachyOS machine**. Goal: take the Windows-verified AULA S75 Pro implementation in this repo, apply it to OpenMouse Desktop source, build it into the user's Flatpak app, install locally, and verify every feature. Read the whole file before running anything. Follow the steps in order. Do not skip the probe gates.

## 0. Context you must know

- Device: AULA S75 Pro keyboard, USB VID `0C45`, PID `800A`, wired USB-C.
- USB composite layout: MI_00 keyboard, MI_02 screen (`FF68:0061`, 4097-byte output reports), MI_03 config (`FF13:0001`, 65-byte feature reports). On Linux these appear as three hidraw nodes under one VID:PID. The driver must select the config/screen nodes by usage page, not just by VID:PID.
- Everything in `patches/` was implemented and live-verified on Windows: lighting modes, per-key colours, keymap, macros, settings, clock sync, TFT screen upload (factory animation, ~2200 chunks, minutes at device pace), TFT preview animation, bundled black-variant device picture, supported-devices entry.
- This repo is personal-build only. Do not try to publish to Flathub. Local Flatpak install on this machine is the target.
- Upstream has no Flatpak manifest (Linux upstream ships a tarball via `install-linux.sh`). The user's Flatpak install is presumably self-built; its manifest lives somewhere on this machine. Finding and reusing it is step 3.
- Never touch firmware/bootloader endpoints. TFT uploads were explicitly requested for testing; always restore the factory animation afterwards (asset: `assets/s75pro-factory.gif`, also in the Desktop patch at `gpui/assets/s75pro-factory.gif`).

## 1. Prerequisites check

Run and record output; stop and report to the user if any fail:

```bash
lsb_release -a || cat /etc/os-release
flatpak list --app
flatpak remotes
lsusb -d 0c45:800a
gh auth status
git --version; node --version; cargo --version
```

Expected: CachyOS (Arch-based, pacman), OpenMouse present as a Flatpak app, keyboard enumerated by `lsusb` when plugged in via USB-C, `gh` logged in as the repo owner.

## 2. Host-side access (udev + hidraw probe) — do this before building

The app's built-in "Fix permissions" rule is **mouse-only** and does not cover keyboard hidraw nodes. Without the extra rule, the app sees the device but cannot open it.

```bash
sudo install -m 644 packaging/99-aula-s75-pro.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules && sudo udevadm trigger
# Replug the keyboard over USB-C now.
python3 scripts/probe_hidraw.py
```

Gate: probe must show three `0c45:800a` hidraw nodes, all `r=True w=True`. If nodes exist but are not writable, the udev rule did not apply — check `udevadm info /sys/class/hidraw/hidrawN`, replug, re-run probe. If no nodes at all, fix USB enumeration first (`lsusb`, `dmesg | tail`). Do not proceed to build verification until the probe passes; building is wasted time without device access.

## 3. Locate the existing Flatpak manifest

```bash
flatpak list --app                       # note the exact app-id, e.g. app.openmouse.desktop
flatpak info --show-permissions <app-id> # note current finish-args, especially devices
find ~ /opt /srv -name "*.yml" -o -name "*.yaml" -o -name "*.json" 2>/dev/null \
  | xargs grep -l "app.openmouse" 2>/dev/null
```

Search likely spots: home directory, `~/flatpak`, previous build dirs (`build-dir/`, `.flatpak-builder/`), shell history (`grep flatpak-builder ~/.bash_history ~/.zsh_history`). If the manifest cannot be found, ask the user where the Flatpak was built from. If it truly does not exist anywhere, fall back to the native route: `./scripts/install-cachyos.sh` without `OPENMOUSE_FLATPAK_MANIFEST` builds from source and installs a launcher; report to the user that no manifest was found and you used the native fallback.

Manifest requirements (edit only these):

1. `finish-args` must contain `--device=all`. There is no valid `--device=hidraw` class. Merge from `packaging/flatpak-aula-s75pro-snippet.yml` if absent. This is also what exposes hidraw for mice, so it should already be there.
2. The application module source must point at the patched Desktop clone (step 4): use `type: dir` with the clone path, or keep the existing git source only if you re-pin it to a commit containing the patches (not recommended locally).
3. Keep the existing dependency-vendoring modules unchanged (cargo vendor dir source, node generated sources). The patches add no new crates and no new npm packages — they only link the sibling `keyboard-protocol` checkout via `file:../keyboard-protocol`. That sibling clone must exist next to the Desktop clone before the build, and the build must be able to read it (for `type: dir` sources outside the manifest directory, copy or symlink both clones inside the build directory if flatpak-builder complains about paths).

`Desktop/package.json` and its lockfile are touched by the patch. If the manifest vendors node modules from the lockfile, regenerate those sources after applying patches (flatpak's npm generator, or the method the existing manifest already uses). Do not hand-edit generated vendor files.

## 4. Clone pinned bases and apply patches (manual, preferred over installer for agent runs)

```bash
mkdir -p ~/src/s75pro-addon-build && cd ~/src/s75pro-addon-build
git clone https://github.com/OpenMouse-Project/keyboard-protocol.git
git clone https://github.com/OpenMouse-Project/Desktop.git
git -C keyboard-protocol checkout 53c81135c3bf32118dfa739b72ca94e7d0987d1c
git -C Desktop checkout f6f2acd92d2f1f1b7c565a76edf3dc8479dbd088
git -C keyboard-protocol apply ~/s75pro-openmouse-addon/patches/keyboard-protocol.patch
git -C Desktop apply ~/s75pro-openmouse-addon/patches/desktop.patch
```

(Adjust the addon repo path to wherever it was cloned.) Verify before continuing:

```bash
test -f Desktop/gpui/js/keyboard-aula-s75pro.ts
test -f Desktop/public/devices/aula-s75-pro.png
test -f Desktop/gpui/assets/s75pro-factory.gif
(cd keyboard-protocol && npm install --no-audit --no-fund && npm run check)
(cd Desktop && npm install --no-audit --no-fund && npm run typecheck && node gpui/js/build.mjs)
```

All must pass. The Desktop binary embeds the JS bundle at build time (`gpui/build.rs`), so editing JS without rebuilding the bundle — or JS without rebuilding Rust — means the app runs stale code. The Flatpak build must run the same three commands inside its build step (the existing manifest's build-commands should already do the bundle step; confirm `node gpui/js/build.mjs` runs before `cargo build`).

`scripts/install-cachyos.sh` automates steps 2–5 and the build; use it when the user wants the one-shot path, but for agent runs prefer the manual steps so each failure is attributable to one stage.

## 5. Build and install the Flatpak

```bash
cd <dir containing the manifest>
flatpak-builder --force-clean --install-deps-from=flathub --install build-dir <manifest>.yml
flatpak list --app | grep -i openmouse
```

Notes:

- `--install` installs into the user installation. If a system (root) installation of the same app-id exists, `flatpak run <app-id>` may pick the system one. Launch explicitly from the user installation during testing: `flatpak run --user <app-id>`. If ambiguity persists, either uninstall the system copy or temporarily change the manifest `app-id` (e.g. suffix `.s75test`) — warn the user first, because a new app-id means a fresh `~/.var/app/<app-id>` config dir.
- Launch from a terminal for the first runs (`flatpak run --user <app-id>`) so JS/device errors print to stderr. Save the log; it is the primary diagnostic when something fails.
- Build failures about network access: Flatpak builds are offline. All dependencies must be declared sources (step 3, item 3). Fix vendoring, never add `--allow-network` style workarounds to the shipped manifest without telling the user.

## 6. Verification checklist (all items, in order)

Physical keyboard connected over USB-C. Restore defaults after any destructive test (see §7).

1. App detects the keyboard; device tile shows the **black** variant picture.
2. Tabs present: Overview, Keys, Lighting, Macros, Advanced.
3. **Lighting:** pick an effect, then set Brightness > 0 (brightness 0 = all lights dark — most common false alarm). Confirm: Static colour, Colourful, Breath, Spectrum, Shuttle visibly differ. Lighting **Off** must be fully dark including Esc; **On** restores the previous effect.
4. **Per-key colours:** board renders aligned with no overlapping keys (Backspace/Home, CapsLock/A, Space/R-Alt, R-Shift/Up were the historical bug). Paint keys; confirm on hardware. Note: after painting, the bridge cache holds RGB 0 — picking a lighting effect immediately afterwards can send black RGB. If lights go dark right after painting, nudge the colour picker or re-pick the colour, then the effect.
5. **Keys tab:** layout aligned; click a key, assign a different action, confirm on hardware, restore.
6. **Macros:** create a macro (e.g. tap A), assign it to a key, save, then physically press that key and confirm the output. (Agent cannot press keys — ask the user to do this step and report.)
7. **Clock sync** button: no error.
8. **TFT screen:** open screen upload, choose a test image, upload (takes minutes — device ACK pace ~137 ms/chunk, app cap 1800 s; do not kill it). Confirm preview animates. Then restore the factory animation (`assets/s75pro-factory.gif` via the app's upload, 2200 chunks) and confirm it plays on the device screen (ask the user to look).
9. **Regression:** existing mouse still detected and controllable; app starts via launcher `flatpak run`.
10. Quit and relaunch the app: device still detected, no permission prompts beyond the udev rule.

Record pass/fail per item. Any failure: capture the terminal log lines around it and go to §8 before retrying blindly.

## 7. Restore state after testing

The physical keyboard persists changes. Leave it as found:

- Lighting: Spectrum/Colourful default (mode 8 or 11, brightness 5) unless the user says otherwise.
- Keymap: restore any key you remapped during test 5.
- Macros: delete test macros, clear test assignments, unless the user wants to keep them.
- TFT: factory animation restored (test 8).
- Per-key colours: if you painted test colours, re-run factory defaults via the app if available, or re-pick an effect — per-key block stays stored but inactive outside per-key mode.

## 8. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Device not in app at all | Sandbox lacks device access, or USB not enumerated | `flatpak info --show-permissions <app-id>` must contain devices=all; `lsusb -d 0c45:800a`; re-run §2 probe on host |
| Device listed, open fails / permission denied | udev rule missing for keyboard nodes (built-in rule is mouse-only) | §2: install `99-aula-s75-pro.rules`, reload, replug, probe must show rw |
| App opens keyboard node but lighting does nothing / wrong device answers | hidraw node selection picked MI_00 instead of config MI_03 (or screen MI_02) | Inspect log; selection must match usage pages `FF13:0001` (config) and `FF68:0061` (screen) among the three `0c45:800a` nodes. Fix in `keyboard-protocol` driver (`src/drivers/aula-s75pro/hid.ts`) interface matching, then regenerate patches (§9) |
| All lights off after picking effect | Brightness 0, or RGB 0 after per-key paint | Set brightness 100; re-pick colour/effect (§6 item 4) |
| Off still shows Esc lit | — | Should not happen with current build: Off sends mode 0 + brightness 0 (Esc fully dark). If Esc stays red, the running binary is stale — check bundle/Rust rebuild in §4 |
| "already busy" errors in log | Poll loop (F5 snapshot every 600 ms) contends with user ops | Usually transient; retry the action. Persistent failure = real bug, capture log |
| TFT upload times out | Impatience or wrong node | Normal duration is minutes; cap is 1800 s. Confirm screen node (MI_02) is the one opened; check ACK pace in `scripts/debug/screen_pace.py` output pattern from Windows session |
| Build: JS changes not reflected in app | Bundle not rebuilt, or Rust not rebuilt after bundle | §4: `node gpui/js/build.mjs` **and** `cargo build` (or flatpak build) — both, in that order |
| Build: offline/network errors | Undeclared dependencies | §3 item 3: vendor via manifest sources; patches add no new deps besides sibling `keyboard-protocol` |

## 9. Commit Linux fixes back to this repo

If Linux verification required code changes (hidraw node selection is the expected one), feed them back so the Windows tree and this repo converge:

```bash
# in each clone, after fixing:
git -C keyboard-protocol diff HEAD --binary > ~/s75pro-openmouse-addon/patches/keyboard-protocol.patch
git -C Desktop diff HEAD --binary > ~/s75pro-openmouse-addon/patches/desktop.patch
cd ~/s75pro-openmouse-addon
git add -A && git commit -m "Linux fix: <what and why>" && git push
```

New untracked files in clones need `git add -N <file>` before diffing, or they will be missing from the patch. Keep pinned SHAs in `BASES.md` unchanged unless deliberately rebasing onto newer upstream (then update `BASES.md` and the SHAs in `scripts/install-cachyos.sh` in the same commit).

## 10. Report to the user

Finish with: probe output, build route used (Flatpak manifest path or native fallback), app-id installed, checklist results per §6 item, any fixes committed back (§9 commit hash), and the §7 restore confirmation. Attach or quote the relevant log lines for any failure. Never claim a feature works that only you saw in UI screenshots — lighting/TFT/macro playback need the physical device (and for macro playback and TFT screen, the user's eyes/fingers).
