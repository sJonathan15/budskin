![Budskin: your photo on the screen of your earbuds](docs/portada-en.jpg)

# Budskin

Put your own photo on the screen of your earbud case, from Linux, over USB.

[Español](README.md) · [Instructions for an AI](AGENTS.md) · [Rescue](docs/RESCATE.md)

Connect the case, pick a photo, place it and install it. Budskin saves a full copy before every change. When it finishes, it reads the whole memory back to check that only that wallpaper changed.

![Demo: a photo is chosen, edited and installed](docs/demo.gif)

- See your photo on a 3D case you can turn, while the app takes its colour.
- Edit it right there: crop, filters, frames and text. You can also see what the clock will cover.
- A set of lights checks the case, the cable, the copy and your rescue. If one is red, nothing is installed.
- Includes a 3D guide to building the ESP32 rescue.
- Everything happens on your computer: no accounts, nothing is sent.
- Available in Spanish and English, with a demo that needs no case.

## Does it work with my earbuds?

| Case | What you can do |
| --- | --- |
| **Busd Pro21** (Jieli AC707N chip, 320x172 screen) | Change its 5 wallpapers and restore them |
| Another case with the same chip | Take a copy. The app does not write to it |
| Anything else | Follow [AGENTS.md](AGENTS.md) to study it, yourself or with an AI |

The app recognises the model by the fingerprint of its firmware, not by its name. A Busd Pro21 with a different firmware version stays read-only.

## Try it without a case

```bash
git clone https://github.com/sJonathan15/budskin && cd budskin
./instalar.sh
./budskin.sh --demo
```

You need Python 3.10 or newer, `git` and `sg_raw` (package `sg3_utils` on Arch and Fedora, `sg3-utils` on Debian and Ubuntu).

## Use it with your case

1. Read the [rescue guide](docs/RESCATE.md) and have the ESP32 built. It is what saves you if something goes wrong, and the app asks about it before every change.
2. Give USB access, once: `./instalar.sh --permisos`. Then unplug the case and plug it back in.
3. Open the app: `./budskin.sh`. The interface is in English and Spanish.

The case can take over a minute to show up. Its screen is off while it is being copied or written: do not unplug it.

It also works without a window: `./budskin.sh instalar 3 photo.jpg`. All commands: `./budskin.sh --help`.

## Risks

The first time, the app shows you the risks and leaves the case alone until you accept them. Full text: [legal notice and risks](AVISO-LEGAL.md#legal-notice-and-risks).

Changing a device's memory can stop it from booting and probably voids its warranty. What Budskin does about it:

- It can only write to the five wallpaper areas. Firmware, menus and settings are out of its reach.
- It only writes if it recognises the exact model.
- It reads the case twice before writing. If the readings differ, the cable cannot be trusted and it does not write.
- It saves a full copy before every change, in `~/.local/share/budskin/copias`.
- It compares the whole memory after writing. If it does not match, it puts the previous wallpaper back.
- If it is cut off halfway, it remembers and offers to repair it.

**Test status (0.2.0):** the format and the writing method were used on real cases with the tools this project grew from. The app has read a real case. Installing and restoring from it have only been tested with the simulated case.

Do not share your copies: they contain the manufacturer's firmware and data from your device.

## Credits

- [jl-uboot-tool](https://github.com/kagaimiq/jl-uboot-tool) by kagaimiq, in the [HeikkiRadu fork](https://github.com/HeikkiRadu/jl-uboot-tool) that adds this chip (MIT): it talks to the case. The installer downloads it from its author.
- [jieli-ble-badge-research](https://github.com/ElectronicCats/jieli-ble-badge-research) by Electronic Cats (MIT): research on the same chip.
- [Jieli chip documentation](https://github.com/kagaimiq/jielie) by kagaimiq.
- [Rubik](https://github.com/googlefonts/rubik) typeface, OFL licence.

Code under the [MIT](LICENSE) licence. The illustrations (`docs/portada*.jpg`, `docs/demo.gif`, `budskin/web/escenario.jpg` and `budskin/demo/`) were generated with Qwen-Image-2.1 and are outside that license: non-commercial use only. The MIRAI name and logo are not covered either. Independent project, not affiliated with Busd or Jieli.
