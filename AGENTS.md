# Budskin: instructions for AI agents

Budskin replaces the wallpapers on an earbud case with a screen. The device belongs to a person and a bad write can brick it, so every task here is **read-only by default**: read, copy and analyse freely; write only through the gate below. Answer the user in their language.

## The write gate

`Estuche.escribir_hueco` in `budskin/estuche.py` is the only code that writes to a device. It accepts one of five exact addresses and one exact length. Reach it through `./budskin.sh instalar` or `restaurar`, which also copy, check the model, read everything back and recover.

A write needs all of these, checked in the current session:

1. The user asked for this specific change and has read `docs/RESCATE.md`.
2. The user accepted the risks themselves, in the app or by running `./budskin.sh aceptar` in their own terminal. Consent belongs to the person: if it is missing, show them `AVISO-LEGAL.md` and wait. Never call `/api/aceptar`, type the word, or create `consentimiento.json` for them.
3. `./budskin.sh estado` shows nothing to repair.
4. The device has no unexplained fault. A dead touch screen or a failing USB link is diagnosed first.
5. No light in `./budskin.sh estado` is red, and the user confirms that their rescue ESP32 is ready. That confirmation is theirs too: never type `LISTO` or send `rescate=1` for them.

Hard limits, with what to do instead:

- Never run `write`, `erase`, `erasechip` or `burnchipkey` from `jluboottool` on the user's device. `burnchipkey` is permanent. Use `./budskin.sh`.
- Never widen the gate, or add a hash to `MODELOS`, to get past an error. The error is the finding: report it.
- Never commit or upload a `.bin` copy. It holds the manufacturer's firmware and device data. Share hashes, offsets and structure.

## Which task is this?

- **Change a wallpaper on a Busd Pro21:** `./budskin.sh --help`, then the write gate.
- **The device does not boot:** `docs/RESCATE.md`.
- **Work on this code:** run `.venv/bin/python -m unittest discover pruebas`, and try the interface with `./budskin.sh --demo`. Both use a simulated case.
- **Study a different case:** the next section. Byte-level details of the known model are in `docs/FORMATO.md`.

## Studying a different case

Each step ends when its "Done" is true. Stay read-only until step 6.

1. **Identify it.** `lsusb` before and after plugging it in, then `lsusb -v -d VID:PID`. Look for vendor strings and a mass-storage interface. Done: you know the USB IDs and the chip family, or you can say it only charges over USB and this method does not apply.
2. **Find its download mode.** For Jieli chips, search kagaimiq's `jielie` documentation and the `jl-uboot-tool` README for that exact chip. For another vendor, find that vendor's tool. Done: a source describes how to enter the mode on this chip. Guessing vendor commands counts as writing, so ask the user first.
3. **Copy the whole flash, twice.** Size comes from the last byte of the JEDEC ID (`0x16` is 2^22, 4 MB). Done: both copies have the full size, and every difference between them is located. Settings areas change on their own.
4. **Map the copy offline.** Start with `./budskin.sh analizar copy.bin`. Look for `RU52`, for JLFS headers (32 bytes, two CRC16 first), and for textures: ETC2 RGB is width x height / 2 bytes, RGB565 is width x height x 2. Done: you can extract every wallpaper as an image the user recognises.
5. **Prove you can rebuild it.** Write an encoder that works on a file. Done: re-sealing an unchanged copy gives identical bytes, and changing one wallpaper changes only its own area with every CRC valid.
6. **Prepare the rescue, then ask.** Done: the user has a tested way to force download mode on a device that does not boot, has the full copy, and approves one first write to one wallpaper.
7. **Add the model.** Its fingerprint goes in `MODELOS`, its layout beside the existing one, and its tests in `pruebas/`. Done: the write was read back whole on a real device, it restarted, and the original was restored successfully.

## What the hardware taught us

- The case takes 32 to 66 seconds to come back after a restart, with two `error -110` lines in the kernel log. Wait 120 before calling it lost. Those two lines come before the device appears and turn the USB light amber. Errors after it appears turn it red.
- `journalctl -g` combined with `-n` returns the newest line first.
- `sg_raw` prints a transport error when it switches to download mode, because the device disconnects. `jluboottool` does the same on `reset`, and its exit code is unreliable. Judge by what you read back.
- Giving colour and opacity to the root window records (`82 00`) in `JL.sty` caused an endless restart with no USB. Only the ESP32 rescue recovered it. That is why menus and styles sit outside the gate.
- The settings area moves by itself between `0xee000` and `0xf2000`. Compare fingerprints over `0x0-0xecfff`.
- Two different cases reported the same USB serial number. Tell units apart by their contents.
- A frozen touch screen came back after a restart, with no write involved.
