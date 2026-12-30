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
    if [ ! -e "$DEST/$f" ]; then                          # never overwrite your edited modules
        # the modules point to ~/.config/waybar/homeassistant; follow XDG_CONFIG_HOME if it's elsewhere
        if [ "$DEST" = "$HOME/.config/waybar/homeassistant" ]; then
            install -m 644 "$f" "$DEST/$f"
        else
            sed "s|\$HOME/.config/waybar/homeassistant|$DEST|g" "$f" > "$DEST/$f"
            chmod 644 "$DEST/$f"
        fi
    fi
done

if [ ! -s "$DEST/.ha-url" ]; then
    read -rp "Home Assistant URL [http://homeassistant.local:8123]: " url
    echo "${url:-http://homeassistant.local:8123}" > "$DEST/.ha-url"
fi
if [ ! -s "$DEST/.ha-token" ]; then
    read -rsp "Long-lived access token (HA → Profile → Security): " tok; echo
    if [ -n "$tok" ]; then
        ( umask 077; echo "$tok" > "$DEST/.ha-token" )
    else
        echo "No token entered: run ./install.sh again, or set HA_TOKEN."
    fi
fi
[ -e "$DEST/.ha-token" ] && chmod 600 "$DEST/.ha-token"
echo "Installed to $DEST. Now add the modules to your waybar config (see README)."
