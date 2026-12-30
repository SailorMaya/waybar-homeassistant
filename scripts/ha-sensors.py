#!/usr/bin/env python3
"""Waybar module: a power plug's draw (W) + a room's temperature from Home Assistant.

Prints one Waybar JSON line per run (used with "interval" in the module).
Edit the ENTITIES below to match your own sensors.

Config (next to this script): .ha-token (long-lived access token) and
optionally .ha-url; the HA_URL / HA_TOKEN environment variables override them.
"""
import html
import json
import os
import pathlib
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent

# ---- edit these ------------------------------------------------------------
POWER_LABEL = "Server"
ROOM_LABEL = "Room"
ENTITIES = {
    "power": "sensor.my_plug_power",          # W
    "current": "sensor.my_plug_current",      # A
    "voltage": "sensor.my_plug_voltage",      # V
    "energy": "sensor.my_plug_energy",        # kWh
    "temp": "sensor.my_room_temperature",     # °C
    "hum": "sensor.my_room_humidity",         # %
    "batt": "sensor.my_room_sensor_battery",  # %
}
# ---------------------------------------------------------------------------


def _read(name):
    try:
        return (HERE / name).read_text().strip()
    except OSError:
        return None


HA = (os.environ.get("HA_URL") or _read(".ha-url") or "http://homeassistant.local:8123").rstrip("/")
TOKEN = os.environ.get("HA_TOKEN") or _read(".ha-token") or ""


class Offline(Exception):
    pass


class AuthError(Exception):
    pass


def get(entity):
    req = urllib.request.Request(
        f"{HA}/api/states/{entity}", headers={"Authorization": f"Bearer {TOKEN}"}
    )
    try:
        with urllib.request.urlopen(req, timeout=4) as r:
            s = json.load(r)["state"]
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise AuthError
        return None                      # 404 etc.: just this entity
    except (urllib.error.URLError, OSError) as e:
        raise Offline from e             # HA unreachable: don't wait on the rest
    except ValueError:
        return None
    return None if s in ("unknown", "unavailable", "") else s


def num(v, fmt="{:.0f}"):
    try:
        return fmt.format(float(v))
    except (TypeError, ValueError):
        return "?"


try:
    v = {k: get(e) for k, e in ENTITIES.items()}
except AuthError:
    print(json.dumps({"text": "󰒍 HA token?", "tooltip": "Home Assistant rejected the token (.ha-token / HA_TOKEN)",
                      "class": "offline"}))
    raise SystemExit
except Offline:
    v = {}

if v.get("power") is None and v.get("temp") is None:
    print(json.dumps({"text": "󰒍 HA offline", "tooltip": "Home Assistant unreachable", "class": "offline"}))
    raise SystemExit

text = f"󰚥 {num(v['power'])} W  󰔏 {num(v['temp'], '{:.1f}')}°C"
tooltip = (
    f"<b>{html.escape(POWER_LABEL, quote=False)}</b>\n"
    f"Power:   {num(v['power'])} W\n"
    f"Current: {num(v['current'], '{:.2f}')} A\n"
    f"Voltage: {num(v['voltage'])} V\n"
    f"Total:   {num(v['energy'], '{:.1f}')} kWh\n\n"
    f"<b>{html.escape(ROOM_LABEL, quote=False)}</b>\n"
    f"Temp:     {num(v['temp'], '{:.1f}')} °C\n"
    f"Humidity: {num(v['hum'])} %\n"
    f"Sensor battery: {num(v['batt'])} %\n\n"
    "Click: refresh"
)
print(json.dumps({"text": text, "tooltip": tooltip, "class": "ok"}))
