<div align="center">

# Rampage RGB for macOS

**Control your Rampage mechanical keyboard's RGB lighting on a Mac.**<br>
No Windows, no kernel extension, no `sudo`, no dependencies.

![macOS](https://img.shields.io/badge/macOS-000000?logo=apple&logoColor=white)
![Python 3](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![Zero dependencies](https://img.shields.io/badge/dependencies-none-2fd27f)
![USB ID 258A:0016](https://img.shields.io/badge/USB-258A%3A0016-ff2e63)

<img src="docs/images/demo.gif" alt="Switching between RGB effects in the Rampage RGB web interface, with a live keyboard preview" width="900">

</div>

## Why?

These keyboards have great lighting built in, and you shouldn't need a Windows PC to change it. This project talks to the keyboard directly over USB HID, so you can pick effects, colours, speed and brightness from your browser or your terminal.

Your settings are stored **in the keyboard's own memory**. Close the app and the lights stay the way you left them.

## Features

- **12 hardware effects**, each with its own brightness and, where the effect supports them, speed, direction and a 7-colour palette
- **Live preview** that animates an on-screen keyboard and reacts to your key presses
- **Two-way sync**: changes you make with the keyboard's Fn shortcuts show up in the app
- **Verified writes**: every change is read back from the keyboard to confirm it was applied
- **Profiles** to save your favourite setups and switch with one click
- **Full CLI** for scripts and shortcuts
- **Zero dependencies**: just Python 3 and the IOKit framework built into macOS

## Is my keyboard supported?

The app works with Rampage keyboards that use the SinoWealth / BY Tech controller with USB ID **`258A:0016`**. To check yours, plug it in and run:

```bash
python3 cli.py status
```

A green ✓ means it was found. Keyboards with a different USB ID are not detected.

## Quick start

You need a Mac with Python 3. There is nothing to `pip install`.

```bash
git clone https://github.com/medonmez/rampage-mac-rgb-controller.git
cd rampage-mac-rgb-controller
./start.sh
```

Your browser opens at `http://127.0.0.1:8765`. If another program already uses that port, pick a different one with `PORT=8770 ./start.sh`.

> [!IMPORTANT]
> macOS may ask for **Input Monitoring** permission on first launch. Open *System Settings → Privacy & Security → Input Monitoring*, enable the terminal app you use, then start the app again.

> [!NOTE]
> The interface and command output are currently in Turkish. Command names and options are in English.

## Effects

<table>
  <tr>
    <td align="center"><img src="docs/images/effect-rainbow-wave.gif" alt="Rainbow wave effect"><br><b>Rainbow Wave</b><br><code>rainbow</code></td>
    <td align="center"><img src="docs/images/effect-rainbow-wheel.gif" alt="Rainbow wheel effect"><br><b>Rainbow Wheel</b><br><code>rainbow_wheel</code></td>
    <td align="center"><img src="docs/images/effect-sine-wave.gif" alt="Sine wave effect"><br><b>Sine Wave</b><br><code>sine_wave</code></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/effect-raindrops.gif" alt="Raindrops effect"><br><b>Raindrops</b><br><code>raindrops</code></td>
    <td align="center"><img src="docs/images/effect-stars.gif" alt="Stars effect"><br><b>Stars</b><br><code>stars</code></td>
    <td align="center"><img src="docs/images/effect-snake.gif" alt="Snake effect"><br><b>Snake</b><br><code>snake</code></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/effect-adorn.gif" alt="Adorn effect"><br><b>Adorn</b><br><code>adorn</code></td>
    <td align="center"><img src="docs/images/effect-color-cycle.gif" alt="Colour cycle effect"><br><b>Colour Cycle</b><br><code>color_cycle</code></td>
    <td align="center"><img src="docs/images/effect-breathing.gif" alt="Breathing effect"><br><b>Breathing</b><br><code>breathing</code></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/effect-static.gif" alt="Static colour effect"><br><b>Static</b><br><code>static</code></td>
    <td align="center"><img src="docs/images/effect-reaction.gif" alt="Reaction effect"><br><b>Reaction</b> ⌨️<br><code>reaction</code></td>
    <td align="center"><img src="docs/images/effect-shadow.gif" alt="Shadow effect"><br><b>Shadow</b> ⌨️<br><code>shadow</code></td>
  </tr>
</table>

⌨️ reacts to key presses. These animations come from the app's live preview, which approximates how each effect looks on the keyboard.

## Command line

```bash
python3 cli.py status                                  # connection and current settings
python3 cli.py mode rainbow --speed 3 --brightness 4 --left
python3 cli.py mode breathing --color "#00B4FF"        # #RRGGBB, palette slot 1-7, or random
python3 cli.py static "#FF8800" -b 3                   # one colour on every key
python3 cli.py off                                     # lights off
python3 cli.py on                                      # lights on
python3 cli.py profile red_dragon                      # apply a saved profile
python3 cli.py custom 1                                # per-key profile stored on the keyboard (1-5)
python3 cli.py list-modes
python3 cli.py list-profiles
```

Speed and brightness go from 0 to 4. Run `python3 cli.py --help` to see every command.

<details>
<summary><b>Full interface screenshot</b></summary>
<br>
<img src="docs/images/screenshot.png" alt="The full web interface: keyboard preview, effects, settings and profiles" width="800">
</details>

## How it works

The keyboard keeps its lighting state in memory pages that can be read and written through HID feature reports. To change something, the app:

1. reads the current settings page from the keyboard,
2. changes only the bytes it needs to,
3. writes the page back, and
4. reads it again to check the change was applied.

The protocol follows the `SinowealthKeyboard16` controller in [OpenRGB](https://openrgb.org). The packet layout is documented at the top of [`protocol.py`](src/driver/protocol.py).

| Path | What it does |
| --- | --- |
| [`cli.py`](cli.py) | Command-line interface |
| [`src/driver/iokit_driver.py`](src/driver/iokit_driver.py) | USB HID access through IOKit and `ctypes` |
| [`src/driver/protocol.py`](src/driver/protocol.py) | Packet format, effects and palettes |
| [`src/server/app.py`](src/server/app.py) | Local web server and REST API |
| [`src/ui/`](src/ui) | Web interface in plain HTML, CSS and JavaScript |

## Troubleshooting

| Problem | Try this |
| --- | --- |
| The app asks for permission | Enable your terminal app under *Input Monitoring*, then restart the app |
| Keyboard not found | Check the USB cable and that the USB ID is `258A:0016` |
| Keyboard is busy | Quit any other app that controls the keyboard |
| The wrong page opens, or port 8765 is taken | Use another port: `PORT=8770 ./start.sh` |

## Contributing

Bug reports and pull requests are welcome. If you [open an issue](https://github.com/medonmez/rampage-mac-rgb-controller/issues), include your keyboard model, your macOS version and the output of `python3 cli.py status`.

If this got your lights working, a ⭐ helps other Rampage owners find it.

## License

MIT

<sub>This is an unofficial project, not affiliated with or endorsed by Rampage or SinoWealth.</sub>
