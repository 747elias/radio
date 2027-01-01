#!/usr/bin/env bash
# Radio TUI setup: install or uninstall
set -euo pipefail

RAW="https://raw.githubusercontent.com/747elias/radio/main/radio-tui.py"
BIN="$HOME/.local/bin"
DATA="$HOME/.local/share/radio-tui"
APPS="$HOME/.local/share/applications"
ICON="$HOME/.local/share/icons/hicolor/scalable/apps/radio.svg"
CONFIG="$HOME/.config/radio-tui"

install_deps() {
  local missing=()
  command -v mpv >/dev/null 2>&1     || missing+=(mpv)
  command -v yt-dlp >/dev/null 2>&1  || missing+=(yt-dlp)
  command -v curl >/dev/null 2>&1    || missing+=(curl)
  command -v python3 >/dev/null 2>&1 || missing+=(python3)
  [ ${#missing[@]} -gt 0 ] || return 0

  echo "Installing: ${missing[*]}"
  if   command -v pacman >/dev/null 2>&1; then sudo pacman -S --needed --noconfirm "${missing[@]/python3/python}"
  elif command -v apt-get >/dev/null 2>&1; then sudo apt-get update && sudo apt-get install -y "${missing[@]}"
  elif command -v dnf >/dev/null 2>&1; then sudo dnf install -y "${missing[@]}"
  elif command -v zypper >/dev/null 2>&1; then sudo zypper install -y "${missing[@]}"
  elif command -v apk >/dev/null 2>&1; then sudo apk add "${missing[@]}"
  elif command -v xbps-install >/dev/null 2>&1; then sudo xbps-install -Sy "${missing[@]}"
  else
    echo "Unknown distribution. Please install manually: ${missing[*]}"; exit 1
  fi
}

install_app() {
  install_deps
  mkdir -p "$BIN" "$DATA" "$APPS" "$(dirname "$ICON")"

  echo "Downloading the latest version..."
  curl -fsSL "$RAW" -o "$DATA/radio-tui.py.new"
  mv "$DATA/radio-tui.py.new" "$DATA/radio-tui.py"

  # Launcher: update if possible, then start
  cat > "$BIN/radio-tui" <<EOF
#!/usr/bin/env bash
APP="$DATA/radio-tui.py"
UPDATE_TMP=\$(mktemp "\$APP.XXXXXX" 2>/dev/null || true)
if [ -n "\$UPDATE_TMP" ]; then
  if curl -fsSL --connect-timeout 3 --max-time 10 "$RAW" -o "\$UPDATE_TMP" 2>/dev/null &&
     [ -s "\$UPDATE_TMP" ] &&
     python3 -c 'import sys; compile(open(sys.argv[1], "rb").read(), "app", "exec")' "\$UPDATE_TMP" 2>/dev/null &&
     ! cmp -s "\$UPDATE_TMP" "\$APP"; then
    mv "\$UPDATE_TMP" "\$APP"
  fi
  rm -f "\$UPDATE_TMP"
fi
exec python3 "\$APP" "\$@"
EOF
  chmod +x "$BIN/radio-tui"
  rm -f "$BIN/radio-tui-app" "$DATA/update.sh" "$DATA/install-radio.sh"

  cat > "$ICON" <<'EOF'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#1e293b"/>
      <stop offset="100%" stop-color="#0f172a"/>
    </linearGradient>
    <linearGradient id="accent" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#38bdf8"/>
      <stop offset="100%" stop-color="#22c55e"/>
    </linearGradient>
  </defs>
  <rect x="4" y="4" width="56" height="56" rx="14" fill="url(#bg)"/>
  <path d="M22 20 L42 12" stroke="url(#accent)" stroke-width="3" stroke-linecap="round"/>
  <rect x="14" y="22" width="36" height="28" rx="6" fill="#1e293b" stroke="url(#accent)" stroke-width="2.5"/>
  <circle cx="25" cy="36" r="7" fill="none" stroke="url(#accent)" stroke-width="2.5"/>
  <circle cx="25" cy="36" r="2.5" fill="url(#accent)"/>
  <line x1="36" y1="30" x2="44" y2="30" stroke="#94a3b8" stroke-width="2.5" stroke-linecap="round"/>
  <line x1="36" y1="36" x2="44" y2="36" stroke="#94a3b8" stroke-width="2.5" stroke-linecap="round"/>
  <line x1="36" y1="42" x2="44" y2="42" stroke="#94a3b8" stroke-width="2.5" stroke-linecap="round"/>
</svg>
EOF

  local exec_cmd="$BIN/radio-tui" terminal="true"
  if command -v omarchy-launch-or-focus-tui >/dev/null 2>&1; then
    exec_cmd="omarchy-launch-or-focus-tui --app-id=org.omarchy.radio $BIN/radio-tui"; terminal="false"
  elif command -v omarchy-launch-tui >/dev/null 2>&1; then
    exec_cmd="omarchy-launch-tui $BIN/radio-tui"; terminal="false"
  fi

  cat > "$APPS/radio.desktop" <<EOF
[Desktop Entry]
Version=1.0
Name=Radio
Comment=Web radio in the terminal
Exec=$exec_cmd
Terminal=$terminal
Type=Application
Icon=$ICON
Categories=AudioVideo;Audio;
Keywords=Radio;FM1;SRF3;SRF Virus;Radio Top;Radio Zürich See;Stream;
EOF
  update-desktop-database "$APPS" 2>/dev/null || true
  echo "Done! Open 'Radio' from your app menu or run: $BIN/radio-tui"
}

uninstall_app() {
  rm -f "$BIN/radio-tui" "$BIN/radio-tui-app" "$APPS/radio.desktop" "$ICON"
  rm -rf "$DATA"
  update-desktop-database "$APPS" 2>/dev/null || true
  local answer=""
  read -rp "Also delete your saved stations? [y/N] " answer || true
  if [[ "$answer" =~ ^[Yy]$ ]]; then rm -rf "$CONFIG"; fi
  echo "Radio TUI has been uninstalled. mpv, curl and Python were kept."
}

[ "$(id -u)" -ne 0 ] || { echo "Please run without sudo."; exit 1; }

echo "Radio TUI setup"
echo "  1) Install"
echo "  2) Uninstall"
echo "  q) Quit"
read -rp "Choose [1/2/q]: " choice
case "$choice" in
  1) install_app ;;
  2) uninstall_app ;;
  q|Q) exit 0 ;;
  *) echo "Invalid choice."; exit 1 ;;
esac
