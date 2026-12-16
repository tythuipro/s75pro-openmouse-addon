# Flatpak build route

Upstream OpenMouse Desktop ships Linux as a tarball (`install-linux.sh`); there is no upstream Flatpak manifest in `OpenMouse-Project/Desktop` and none found under the Flathub org. This addon therefore builds a local Flatpak from a manifest you supply (from your existing self-built Flatpak setup on CachyOS), with the patched Desktop source.

## Steps

1. Locate your manifest. If OpenMouse is installed as a Flatpak:

   ```bash
   flatpak list --app
   flatpak info --show-permissions <app-id>
   ```

   The manifest itself lives wherever you built it (often `~/flatpak/` or a clone of your build repo). If no Flatpak install exists, use the native route in `scripts/install-cachyos.sh` instead.

2. Merge `../packaging/flatpak-aula-s75pro-snippet.yml`: ensure `--device=all` is present in `finish-args`. There is no valid `--device=hidraw` class; do not invent one. `--device=all` is what exposes hidraw nodes for the keyboard config/screen interfaces (and for mice).

3. Point the app module source at the patched clone:

   ```yaml
   sources:
     - type: dir
       path: /home/<you>/src/s75pro-addon-build/Desktop
   ```

   Make sure sibling `keyboard-protocol` clone exists next to `Desktop` before building, because Desktop's JS deps link it via `file:../keyboard-protocol`. Sandbox builds with `type: dir` outside the manifest directory can trip flatpak-builder path checks; if so, copy/symlink the clones inside your Flatpak build directory first.

4. Build + install:

   ```bash
   OPENMOUSE_FLATPAK_MANIFEST=/path/to/manifest.yml ../scripts/install-cachyos.sh
   # or manually:
   flatpak-builder --force-clean build-dir manifest.yml
   flatpak-builder --install build-dir manifest.yml
   ```

5. Host udev rule still required (sandbox cannot install it): `../packaging/99-aula-s75-pro.rules` → `/etc/udev/rules.d/`, reload, replug.

## Notes

- The installer script greps the manifest for `--device=all` and aborts with instructions if missing; it never edits YAML blind.
- If an existing Flatpak app is detected but no manifest path is given, the script falls back to the native build and prints the detected app-id.
