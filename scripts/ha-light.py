#!/usr/bin/env python3
"""Waybar: Home Assistant light control.

  ha-light.py toggle <entity_id> [name]   toggle the light (left click)
  ha-light.py menu   <entity_id>          dropdown with on/off, brightness,
                                          color temperature and (if the lamp
                                          can) colors (right click)

Only the controls the lamp supports are shown. Right-click again, press Esc,
or move the mouse away to close the menu.
Config (next to this script): .ha-token (long-lived access token) and
optionally .ha-url; the HA_URL / HA_TOKEN environment variables override them.
"""
import json
import os
import signal
import subprocess
import sys
import threading
import time
import urllib.request

HERE = os.path.dirname(os.path.realpath(__file__))
TOKEN_FILE = os.path.join(HERE, ".ha-token")
URL_FILE = os.path.join(HERE, ".ha-url")
ICON = os.path.join(HERE, "assets", "lamp.svg")


def _ha_url():
    if os.environ.get("HA_URL"):
        return os.environ["HA_URL"].rstrip("/")
    try:
        return open(URL_FILE).read().strip().rstrip("/")
    except OSError:
        return "http://homeassistant.local:8123"


HA_URL = _ha_url()
RUNTIME = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
PIDFILE = os.path.join(RUNTIME, "waybar-ha-light.pid")
WIDTH = 320
CLOSE_AFTER_LEAVE_MS = 1200
CLOSE_IF_UNTOUCHED_MS = 10000

PRESETS = [  # name, rgb
    ("Red", (255, 40, 30)), ("Orange", (255, 120, 0)), ("Yellow", (255, 210, 40)),
    ("Green", (40, 220, 60)), ("Cyan", (0, 220, 230)), ("Blue", (40, 80, 255)),
    ("Purple", (150, 50, 255)), ("Pink", (255, 70, 190)),
]


# ------------------------------------------------------------------ HA API
def token():
    return os.environ.get("HA_TOKEN") or open(TOKEN_FILE).read().strip()


def ha(method, path, body=None):
    req = urllib.request.Request(HA_URL + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {token()}",
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        raw = r.read()
        return json.loads(raw) if raw else None


def notify(text):
    subprocess.run(["dunstify", "-i", ICON, "HomeAssistant", text], check=False)


def toggle(entity, name=None):
    try:
        before = ha("GET", f"/api/states/{entity}")
        ha("POST", "/api/services/light/toggle", {"entity_id": entity})
    except Exception as e:
        notify(f"Can't reach Home Assistant: {e}")
        return
    label = name or before["attributes"].get("friendly_name", entity)
    # Lamps (Zigbee especially) often report their new state only after the
    # service call returns, so the state is predicted from the old one.
    if before["state"] in ("on", "off"):
        notify(f"{label} turned {'off' if before['state'] == 'on' else 'on'}")
    else:
        notify(f"{label} toggled")


# ------------------------------------------------------------------ menu
def _find_layer_shell():
    import ctypes.util
    for path in ("/usr/lib/libgtk4-layer-shell.so", "/usr/lib64/libgtk4-layer-shell.so",
                 "/usr/lib/x86_64-linux-gnu/libgtk4-layer-shell.so",
                 "/usr/lib/aarch64-linux-gnu/libgtk4-layer-shell.so"):
        if os.path.exists(path):
            return path
    name = ctypes.util.find_library("gtk4-layer-shell")
    return name or ""


LAYER_SHELL_LIB = _find_layer_shell()


def _is_our_menu(pid):
    """True if pid is a running ha-light.py menu (not a reused pid)."""
    try:
        cmd = open(f"/proc/{pid}/cmdline", "rb").read().split(b"\0")
    except OSError:
        return False
    return any(a.endswith(b"ha-light.py") for a in cmd) and b"menu" in cmd


def run_menu(entity):
    # second right-click on the same lamp closes its menu; another lamp replaces it
    try:
        pid, open_entity = open(PIDFILE).read().split()
        pid = int(pid)
        if not _is_our_menu(pid):
            raise ValueError("stale pidfile")
        os.kill(pid, signal.SIGTERM)
        if open_entity == entity:
            return
        time.sleep(0.2)
    except (OSError, ValueError):
        pass
    if LAYER_SHELL_LIB and LAYER_SHELL_LIB not in os.environ.get("LD_PRELOAD", ""):
        os.environ["LAYER_SHELL_ORIG_PRELOAD"] = os.environ.get("LD_PRELOAD", "")
        os.environ["LD_PRELOAD"] = (LAYER_SHELL_LIB + " " + os.environ.get("LD_PRELOAD", "")).strip()
        os.execv(sys.executable, [sys.executable] + sys.argv)
    if "LAYER_SHELL_ORIG_PRELOAD" in os.environ:
        # Loaded at startup now. Don't pass it on to the programs this script starts (hyprctl & co.):
        # it would load GTK4 into each of them.
        _orig_preload = os.environ.pop("LAYER_SHELL_ORIG_PRELOAD")
        if _orig_preload:
            os.environ["LD_PRELOAD"] = _orig_preload
        else:
            os.environ.pop("LD_PRELOAD", None)

    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    gi.require_version("Gtk4LayerShell", "1.0")
    from gi.repository import Gdk, GLib, Gtk
    from gi.repository import Gtk4LayerShell as LayerShell

    CSS = """
    window.halight { background: transparent; }
    .panel { background-color: rgb(27, 26, 38); border: 1px solid rgba(255, 255, 255, 0.15);
             border-radius: 14px; padding: 12px 16px 14px 16px; }
    .title { font-weight: bold; }
    .label { opacity: 0.75; }
    .value { min-width: 4em; font-feature-settings: "tnum"; }
    .hint { opacity: 0.6; font-size: 0.9em; }
    scale { min-height: 22px; }
    scale.temp trough { background-image: linear-gradient(to right, #ff9a3c, #fff1d6, #cfe3ff); min-height: 6px; }
    button.swatch, button.swatch:hover, button.swatch:active {
        min-width: 24px; min-height: 24px; padding: 0; margin: 0; border-radius: 12px;
        background-image: none; box-shadow: none; border: 2px solid rgba(255, 255, 255, 0.25); }
    button.swatch:hover { border-color: white; }
    .picker button { min-height: 24px; padding: 0 4px; }
    """ + "".join("button.swatch.c%d, button.swatch.c%d:hover { background-color: rgb(%d,%d,%d); }\n" % (i, i, *rgb)
                  for i, (_, rgb) in enumerate(PRESETS))

    class Sender:
        """Sends the newest settings to HA; changes made while a request is
        running are merged, so dragging a slider doesn't queue requests."""
        def __init__(self):
            self.pending, self.busy, self.cond = {}, False, threading.Condition()
            threading.Thread(target=self.loop, daemon=True).start()

        def send(self, **data):
            with self.cond:
                if "_off" in data:                       # off wins over anything queued
                    self.pending.clear()
                else:
                    self.pending.pop("_off", None)       # any change turns the lamp on
                if "color_temp_kelvin" in data:
                    self.pending.pop("rgb_color", None)
                if "rgb_color" in data:
                    self.pending.pop("color_temp_kelvin", None)
                self.pending.update(data)
                self.cond.notify()

        def idle(self):
            with self.cond:
                return not self.pending and not self.busy

        def loop(self):
            while True:
                with self.cond:
                    while not self.pending:
                        self.cond.wait()
                    data, self.pending, self.busy = self.pending, {}, True
                try:
                    data.pop("_on", None)
                    if data.pop("_off", False):
                        ha("POST", "/api/services/light/turn_off", {"entity_id": entity})
                    else:
                        ha("POST", "/api/services/light/turn_on", dict(data, entity_id=entity))
                except Exception as e:
                    print(f"HA error: {e}", file=sys.stderr)
                finally:
                    with self.cond:
                        self.busy = False

    sender = Sender()

    class Menu(Gtk.ApplicationWindow):
        def __init__(self, app, st):
            super().__init__(application=app)
            self.add_css_class("halight")
            a = st["attributes"]
            modes = set(a.get("supported_color_modes") or [])
            self.timers, self.leave_timer, self.entered = {}, None, False

            LayerShell.init_for_window(self)
            LayerShell.set_namespace(self, "waybar-ha-light")
            LayerShell.set_layer(self, LayerShell.Layer.OVERLAY)
            LayerShell.set_keyboard_mode(self, LayerShell.KeyboardMode.ON_DEMAND)
            LayerShell.set_anchor(self, LayerShell.Edge.TOP, True)
            LayerShell.set_anchor(self, LayerShell.Edge.LEFT, True)
            self.place_under_cursor()

            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            box.add_css_class("panel")
            box.set_size_request(WIDTH, -1)

            head = Gtk.Box(spacing=10)
            title = Gtk.Label(label=a.get("friendly_name", entity), xalign=0, hexpand=True)
            title.add_css_class("title")
            head.append(title)
            self.switch = Gtk.Switch(active=st["state"] == "on", valign=Gtk.Align.CENTER)
            self.switch.connect("notify::active", self.on_switch)
            head.append(self.switch)
            box.append(head)

            if modes - {"onoff"}:
                bri = round((a.get("brightness") or 255) * 100 / 255)
                self.bri = self.slider(box, "Brightness", 1, 100, max(1, bri), lambda v: f"{v}%",
                                       lambda v: sender.send(brightness_pct=v))
            if "color_temp" in modes:
                lo, hi = a.get("min_color_temp_kelvin") or 2000, a.get("max_color_temp_kelvin") or 6500
                cur = a.get("color_temp_kelvin") or (lo + hi) // 2
                s = self.slider(box, "White", lo, hi, cur, lambda v: f"{v} K",
                                lambda v: sender.send(color_temp_kelvin=v), step=50)
                s.add_css_class("temp")
            if modes & {"xy", "hs", "rgb", "rgbw", "rgbww"}:
                lab = Gtk.Label(label="Color", xalign=0)
                lab.add_css_class("label")
                box.append(lab)
                row = Gtk.Box(spacing=6)
                for i, (name, rgb) in enumerate(PRESETS):
                    b = Gtk.Button(tooltip_text=name, valign=Gtk.Align.CENTER)
                    b.add_css_class("swatch")
                    b.add_css_class(f"c{i}")
                    b.connect("clicked", lambda _b, rgb=rgb: self.color(rgb))
                    row.append(b)
                pick = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False), tooltip_text="Other color…",
                                             hexpand=True, halign=Gtk.Align.END, valign=Gtk.Align.CENTER)
                pick.add_css_class("picker")
                pick.connect("notify::rgba", lambda w, _p: self.color(
                    tuple(round(c * 255) for c in (w.get_rgba().red, w.get_rgba().green, w.get_rgba().blue))))
                row.append(pick)
                box.append(row)
            self.set_child(box)

            keys = Gtk.EventControllerKey()
            keys.connect("key-pressed", lambda c, k, *x: k == Gdk.KEY_Escape and self.close())
            self.add_controller(keys)
            motion = Gtk.EventControllerMotion()
            motion.connect("enter", self.on_enter)
            motion.connect("leave", self.on_leave)
            self.add_controller(motion)
            GLib.timeout_add(CLOSE_IF_UNTOUCHED_MS, lambda: (not self.entered and self.close()) or False)

        def slider(self, box, label, lo, hi, value, fmt, apply, step=1):
            head = Gtk.Box()
            l = Gtk.Label(label=label, xalign=0, hexpand=True)
            l.add_css_class("label")
            v = Gtk.Label(label=fmt(value), xalign=1)
            v.add_css_class("value")
            head.append(l)
            head.append(v)
            s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step)
            s.set_draw_value(False)
            s.set_value(value)

            def changed(scale):
                val = int(min(hi, max(lo, round(scale.get_value() / step) * step)))
                v.set_text(fmt(val))
                if label in self.timers:
                    GLib.source_remove(self.timers[label][0])
                self.timers[label] = (GLib.timeout_add(120, self.fire, label, apply, val), apply, val)
            s.connect("value-changed", changed)
            box.append(head)
            box.append(s)
            return s

        def fire(self, key, apply, val):
            self.timers.pop(key, None)
            apply(val)
            self.mark_on()
            return False

        def color(self, rgb):
            sender.send(rgb_color=list(rgb))
            self.mark_on()

        def mark_on(self):
            # changing brightness/colour turns the lamp on; reflect that in the switch
            if not self.switch.get_active():
                self.switch.handler_block_by_func(self.on_switch)
                self.switch.set_active(True)
                self.switch.handler_unblock_by_func(self.on_switch)

        def on_switch(self, sw, _p):
            sender.send(**({"_on": True} if sw.get_active() else {"_off": True}))

        def place_under_cursor(self):
            try:
                cx, cy = (int(x) for x in subprocess.check_output(["hyprctl", "cursorpos"], text=True).split(","))
                mons = json.loads(subprocess.check_output(["hyprctl", "monitors", "-j"], text=True))
            except Exception:
                return
            for m in mons:
                w, h = m["width"] / m["scale"], m["height"] / m["scale"]
                if m.get("transform", 0) % 2:                # rotated 90/270
                    w, h = h, w
                if m["x"] <= cx < m["x"] + w and m["y"] <= cy < m["y"] + h:
                    for gm in Gdk.Display.get_default().get_monitors():
                        if gm.get_connector() == m["name"]:
                            LayerShell.set_monitor(self, gm)
                    left = int(cx - m["x"] - WIDTH / 2)
                    LayerShell.set_margin(self, LayerShell.Edge.LEFT, max(8, min(left, int(w) - WIDTH - 40)))
                    LayerShell.set_margin(self, LayerShell.Edge.TOP, 6)
                    return

        def on_enter(self, *_):
            self.entered = True
            if self.leave_timer:
                GLib.source_remove(self.leave_timer)
                self.leave_timer = None

        def on_leave(self, *_):
            if self.leave_timer:
                GLib.source_remove(self.leave_timer)
            self.leave_timer = GLib.timeout_add(CLOSE_AFTER_LEAVE_MS, lambda: self.close() or False)

        def do_close_request(self):
            for key, (src, apply, val) in list(self.timers.items()):   # send what's still pending
                GLib.source_remove(src)
                apply(val)
            self.timers.clear()
            return False

    try:
        st = ha("GET", f"/api/states/{entity}")
    except Exception as e:
        notify(f"Can't reach Home Assistant: {e}")
        return
    open(PIDFILE, "w").write(f"{os.getpid()} {entity}")
    try:
        app = Gtk.Application()
        css = Gtk.CssProvider()
        css.load_from_string(CSS)

        def activate(a):
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_USER + 10)
            Menu(a, st).present()
        app.connect("activate", activate)
        def on_term(*_):
            def close_all():
                for w in app.get_windows():
                    w.close()                    # sends what's still pending (do_close_request)
                app.quit()
            GLib.idle_add(close_all)
        signal.signal(signal.SIGTERM, on_term)
        app.run([])
        deadline = time.time() + 5
        while time.time() < deadline and not sender.idle():
            time.sleep(0.05)
    finally:
        try:
            if open(PIDFILE).read().split()[0] == str(os.getpid()):
                os.unlink(PIDFILE)
        except (OSError, IndexError):
            pass


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("toggle", "menu"):
        sys.exit(__doc__)
    if sys.argv[1] == "toggle":
        toggle(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    else:
        run_menu(sys.argv[2])
