#!/usr/bin/env bash
# Copies the scripts to ~/.config/waybar/homeassistant and sets up the token file.
set -euo pipefail
cd "$(dirname "$0")"
DEST="${XDG_CONFIG_HOME:-$HOME/.config}/waybar/homeassistant"
mkdir -p "$DEST/assets" "$DEST/modules"
install -m 755 scripts/ha-light.py scripts/ha-sensors.py "$DEST/"
install -m 644 assets/lamp.svg "$DEST/assets/"
rm -f "$DEST/assets/home-assistant-icon-white.png"
for f in modules/*.jsonc; do
    [ -e "$DEST/$f" ] || install -m 644 "$f" "$DEST/$f"   # never overwrite your edited modules
done

if [ ! -s "$DEST/.ha-url" ]; then
    read -rp "Home Assistant URL [http://homeassistant.local:8123]: " url
    echo "${url:-http://homeassistant.local:8123}" > "$DEST/.ha-url"
fi
if [ ! -s "$DEST/.ha-token" ]; then
    read -rsp "Long-lived access token (HA → Profile → Security): " tok; echo
    ( umask 077; echo "$tok" > "$DEST/.ha-token" )
fi
chmod 600 "$DEST/.ha-token"
echo "Installed to $DEST. Now add the modules to your waybar config (see README)."
