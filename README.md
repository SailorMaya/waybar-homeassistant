# waybar-homeassistant

<img src="assets/banner.png" alt="waybar-homeassistant">

Home Assistant modules for [Waybar](https://github.com/Alexays/Waybar) on Hyprland.

## Screenshots

| Lamp buttons | Menu: lamp with color | Menu: white-only lamp | Sensor pill tooltip |
|---|---|---|---|
| ![Lamp buttons in Waybar](screenshots/buttons.png) | ![Right-click menu with brightness, white and color controls](screenshots/menu-color-lamp.png) | ![Right-click menu with brightness and white controls](screenshots/menu-white-lamp.png) | ![Sensor pill with tooltip showing power and room temperature](screenshots/sensors-tooltip.png) |

The menu shows only what each lamp supports: the second lamp has no color, so it has no color row.

## What's in it

### Lamp buttons: `ha-light.py`

A Waybar button for each Home Assistant light.

- **Left click** toggles the light and sends a notification ("Room Lamp turned on"). If Home Assistant can't be reached, the notification says so.
- **Right click** opens a small dropdown under the cursor. It has:
  - an on/off switch
  - a brightness slider
  - a white color-temperature slider (warm to cool, using the lamp's own Kelvin range)
  - color swatches and a color picker, if the lamp supports color

  The menu shows only the controls the lamp supports. While you drag a slider, only the latest value is sent, so Home Assistant doesn't get a flood of requests. The menu closes on a second right-click, on Esc, or about a second after the mouse leaves it. If you never hover over it, it closes after 10 s.

```
ha-light.py toggle <entity_id> [name]
ha-light.py menu   <entity_id>
```

### Sensor pill: `ha-sensors.py`

Shows a power plug's draw and a room's temperature, for example "⚡ 142 W 🌡 21.4°C" (the real icons come from a Nerd Font; see the screenshot). The tooltip adds current, voltage, total kWh, humidity and the sensor's battery. It updates every 30 s; click it to refresh now. When Home Assistant can't be reached it shows `HA offline` within a few seconds, and if the token is rejected it shows `HA token?`. Both use CSS class `offline`.

## Requirements

- Waybar, Hyprland (the menu uses `hyprctl` to find the cursor and monitor)
- Python 3. Both scripts use only the standard library to talk to Home Assistant.
- For the right-click menu: GTK 4, PyGObject and gtk4-layer-shell
- `dunst` (`dunstify`) for the toggle notifications
- A Nerd Font for the sensor icons

Arch:

```sh
sudo pacman -S python-gobject gtk4 gtk4-layer-shell dunst
```

## Install

1. In Home Assistant, open your **Profile → Security → Long-lived access tokens** and create a token.
2. Run the installer:

   ```sh
   git clone https://github.com/SailorMaya/waybar-homeassistant.git
   cd waybar-homeassistant
   ./install.sh
   ```

   This copies everything to `~/.config/waybar/homeassistant/` and asks for your Home Assistant URL and token. They're saved as `.ha-url` and `.ha-token` (mode 600) next to the scripts and are never committed. You can also set the `HA_URL` and `HA_TOKEN` environment variables, which take precedence over the files.

3. Set your entities:
   - **Lamps:** in `~/.config/waybar/homeassistant/modules/ha-lamp.jsonc`, replace `light.my_lamp` with your light's entity ID (find it under Settings → Devices & services → Entities). For a second lamp, copy the block and give it a new name such as `custom/ha-lamp-bed`.
   - **Sensors:** edit the `ENTITIES` dict and the labels at the top of `~/.config/waybar/homeassistant/ha-sensors.py`.

4. Add the modules to your Waybar config:

   ```jsonc
   {
     "include": [
       "~/.config/waybar/homeassistant/modules/ha-lamp.jsonc",
       "~/.config/waybar/homeassistant/modules/ha-sensors.jsonc"
     ],
     "modules-right": ["custom/ha-sensors", "custom/ha-lamp"]
   }
   ```

   Optionally, copy the rules in `style.css` into your Waybar stylesheet.

5. Reload Waybar: `pkill -SIGUSR2 waybar`.

To check a script outside Waybar, run `~/.config/waybar/homeassistant/ha-sensors.py` (it should print JSON), or run `ha-light.py menu light.your_lamp` from a terminal to see its errors.

## Notes

- **Styling:** the menu's colors are set in the `CSS` string in `ha-light.py`. Its style provider uses priority `USER + 10`, because some GTK themes (HyDE/wallbash) otherwise override its button colors.
- **Updating:** run `./install.sh` again. It replaces the scripts but keeps your module files, URL and token.
- **Signal:** the sensor module uses signal 11. If another module already uses 11, change `signal` and the `pkill -RTMIN+N` to a free number.
- **Claude Usage:** I made these modules myself but had Claude improve them. The install script is made by Claude.

## License

[MIT](LICENSE). This covers everything in the repo, including the notification icon `assets/lamp.svg`. Home Assistant is a trademark of the Open Home Foundation; this project isn't affiliated with or endorsed by it.
