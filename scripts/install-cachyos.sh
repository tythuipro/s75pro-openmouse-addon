#!/usr/bin/env bash
# S75 Pro OpenMouse addon installer for CachyOS (personal build).
#
#   ./scripts/install-cachyos.sh
#   OPENMOUSE_FLATPAK_MANIFEST=/path/to/manifest.yml ./scripts/install-cachyos.sh   # Flatpak route
#   SKIP_DEPS=1 ./scripts/install-cachyos.sh                                         # skip pacman
#
# Steps: deps -> udev rule -> hidraw probe -> clone upstream at pinned SHAs
# -> apply patches -> npm checks -> Flatpak build (if manifest given) or
# native cargo build + launcher install. See README.md and BASES.md.
set -euo pipefail

ADDON_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="${HOME}/src/s75pro-addon-build"
KB_DIR="${WORK}/keyboard-protocol"
DESKTOP_DIR="${WORK}/Desktop"
KB_SHA="53c81135c3bf32118dfa739b72ca94e7d0987d1c"
DESKTOP_SHA="f6f2acd92d2f1f1b7c565a76edf3dc8479dbd088"
KB_URL="https://github.com/OpenMouse-Project/keyboard-protocol.git"
DESKTOP_URL="https://github.com/OpenMouse-Project/Desktop.git"
MP_DIR="${WORK}/mouse-protocol"
MP_SHA="6c8196dedfa5a3ee5a280832bd87f9f74378f29f"
MP_URL="https://github.com/OpenMouse-Project/mouse-protocol.git"

step() { printf '\n== %s ==\n' "$1"; }
die() { printf 'ERROR: %s\n' "$1" >&2; exit 1; }

command -v git >/dev/null || die "git missing. Install: sudo pacman -S git"

# --- 1. Dependencies ---------------------------------------------------------
if [[ "${SKIP_DEPS:-0}" != "1" && -x /usr/bin/pacman ]]; then
  step "Installing dependencies (pacman)"
  sudo pacman -S --needed --noconfirm \
    base-devel nodejs npm rustup libudev hidapi flatpak flatpak-builder \
    libxcb xkbcommon wayland vulkan-icd-loader polkit curl tar python
fi
command -v cargo >/dev/null || die "cargo missing. Run: rustup default stable (after installing rustup)"
command -v node >/dev/null || die "node missing. Install: sudo pacman -S nodejs npm"
command -v python3 >/dev/null || die "python3 missing. Install: sudo pacman -S python"

# --- 2. udev rule -------------------------------------------------------------
step "Installing udev rule (99-aula-s75-pro.rules)"
sudo install -m 644 "${ADDON_DIR}/packaging/99-aula-s75-pro.rules" /etc/udev/rules.d/
sudo udevadm control --reload-rules
sudo udevadm trigger || true
echo "Replug the keyboard now if it was already plugged in."

# --- 3. hidraw probe (warn only) ----------------------------------------------
step "Probing hidraw nodes for 0c45:800a"
if ! python3 "${ADDON_DIR}/scripts/probe_hidraw.py"; then
  echo "WARNING: probe failed. Continuing; fix udev permissions/replug before launching the app."
fi

# --- 4. Clone pinned bases + apply patches ------------------------------------
clone_pinned() {
  local url="$1" dir="$2" sha="$3" patch="$4"
  mkdir -p "${WORK}"
  if [[ ! -d "${dir}/.git" ]]; then
    git clone "${url}" "${dir}"
  fi
  local head
  head="$(git -C "${dir}" rev-parse HEAD)"
  # Apply first if needed, then verify; a dirty tree at another SHA is a hard stop.
  if git -C "${dir}" apply --check --reverse "${patch}" 2>/dev/null; then
    echo "Patch already applied in ${dir}"
  else
    if [[ "${head}" != "${sha}" ]]; then
      if [[ -n "$(git -C "${dir}" status --porcelain)" ]]; then
        die "${dir} is dirty and not at pinned SHA ${sha}. Inspect, then: git -C ${dir} reset --hard ${sha}"
      fi
      git -C "${dir}" checkout "${sha}"
    fi
    if git -C "${dir}" apply --check "${patch}"; then
      git -C "${dir}" apply "${patch}"
      echo "Applied $(basename "${patch}")"
    else
      die "Patch does not apply cleanly in ${dir} (base moved?). Re-read BASES.md / regenerate patch."
    fi
  fi
  head="$(git -C "${dir}" rev-parse HEAD)"
  [[ "${head}" == "${sha}" ]] || die "${dir} HEAD ${head} != pinned ${sha}"
}

step "Cloning pinned bases into ${WORK}"
clone_pinned "${KB_URL}" "${KB_DIR}" "${KB_SHA}" "${ADDON_DIR}/patches/keyboard-protocol.patch"
clone_pinned "${MP_URL}" "${MP_DIR}" "${MP_SHA}" "${ADDON_DIR}/patches/mouse-protocol.patch"
clone_pinned "${DESKTOP_URL}" "${DESKTOP_DIR}" "${DESKTOP_SHA}" "${ADDON_DIR}/patches/desktop.patch"

# --- 5. JS checks --------------------------------------------------------------
step "keyboard-protocol: npm install + check"
(cd "${KB_DIR}" && npm install --no-audit --no-fund && npm run check)

step "Desktop: npm install + typecheck + bundle"
(cd "${DESKTOP_DIR}" && npm install --no-audit --no-fund && npm run typecheck && node gpui/js/build.mjs)

# --- 6. Build + install ---------------------------------------------------------
MANIFEST="${OPENMOUSE_FLATPAK_MANIFEST:-}"
if [[ -n "${MANIFEST}" ]]; then
  step "Flatpak build from ${MANIFEST}"
  [[ -f "${MANIFEST}" ]] || die "Manifest not found: ${MANIFEST}"
  grep -q -- "--device=all" "${MANIFEST}" \
    || die "Manifest lacks --device=all. Merge packaging/flatpak-aula-s75pro-snippet.yml first (see flatpak/README.md)."
  command -v flatpak-builder >/dev/null || die "flatpak-builder missing. Install: sudo pacman -S flatpak-builder"
  flatpak-builder --force-clean --install "${WORK}/build-dir" "${MANIFEST}"
  echo "Flatpak installed. Launch your OpenMouse Flatpak app-id."
else
  EXISTING_FLATPAK="$(flatpak list --app 2>/dev/null | grep -i openmouse || true)"
  if [[ -n "${EXISTING_FLATPAK}" ]]; then
    echo "NOTE: existing Flatpak install detected ($EXISTING_FLATPAK)."
    echo "No manifest given, so falling back to native build. For Flatpak route:"
    echo "  OPENMOUSE_FLATPAK_MANIFEST=/path/to/manifest.yml $0"
  fi
  step "Native build (cargo release)"
  (cd "${DESKTOP_DIR}/gpui" && cargo build --release)
  mkdir -p "${HOME}/.local/bin" "${HOME}/.local/share/applications"
  cat > "${HOME}/.local/bin/openmouse-gpui-s75" <<EOF
#!/usr/bin/env bash
cd "${DESKTOP_DIR}/gpui" && exec "${DESKTOP_DIR}/gpui/target/release/openmouse-gpui" "\$@"
EOF
  chmod +x "${HOME}/.local/bin/openmouse-gpui-s75"
  cat > "${HOME}/.local/share/applications/app.openmouse.desktop.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=OpenMouse Desktop (S75 Pro addon)
Exec=${HOME}/.local/bin/openmouse-gpui-s75
Icon=openmouse
Categories=Utility;
EOF
  echo "Installed launcher: ${HOME}/.local/bin/openmouse-gpui-s75"
fi

step "Done"
cat <<'EOF'
Verify (see README checklist):
  1. Replug keyboard over USB-C if udev rule was just installed.
  2. Launch OpenMouse, open the AULA S75 Pro device.
  3. Lighting: pick an effect with Brightness > 0. Off = fully dark.
  4. Test per-key paint, Keys layout, macro assign + physical playback,
     clock sync, TFT upload/restore.
EOF
