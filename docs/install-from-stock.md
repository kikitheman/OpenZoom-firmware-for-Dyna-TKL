# From the original firmware to OpenZoom

For a Meletrix **Zoom TKL Dyna** that still runs the vendor's firmware, on Windows 10 or 11. Plan about 20 minutes.

There are two firmwares, and you replace them in this order: first the **keyboard**, then the **screen**. The app can only reach the screen
module through the new keyboard firmware.

> **At your own risk, no warranty.** Flashing can leave the keyboard unusable until you recover it ([recovery](flashing.md)). OpenZoom is not
> made or supported by Meletrix. Step 5 (replacing the vendor's *screen* firmware from the app) has been tested on one keyboard only, whose
> screen already ran OpenZoom; on a screen with the vendor's firmware it is **not yet tested**.

## 1. Get ready
1. Plug the keyboard in with a **USB data cable**, directly into the computer, not through a hub.
2. Close the vendor's app and its web configurator, and the phone app if it is connected to the screen.
3. Write down key changes you made: the keymap, macros and lighting start fresh.
4. From the [newest release](https://github.com/kikitheman/OpenZoom-firmware-for-Dyna-TKL/releases/latest) download
   - `OpenZoom-TKL-Dyna-<version>-windows-flasher.zip` (`...-flasher-beta.zip` for a beta)
   - `OpenZoomTKLToolbox-<version>-windows.zip`
5. Unzip **both completely**, each into a folder of its own. Do not start anything from inside the zip.

## 2. Flash the keyboard
1. In the flasher folder, double-click **Flash_OpenZoom.bat**. If Windows warns about an unknown publisher: *More info*, *Run anyway*.
2. It checks the firmware file. Press **Y** to continue.
3. At "Waiting for the keyboard in DFU mode", hold **Left Shift + Right Shift + B** until it says the keyboard was found. The keyboard stops
   typing and its lights may go off; that is normal.
   If nothing happens: hold the DFU button on the underside of the circuit board while you plug in the cable.
4. The tool saves your original firmware into its **backups** folder, then flashes OpenZoom. Do not unplug the cable.
5. At "DONE" the keyboard restarts. If a Shift key seems stuck, press both once.

**Copy the file from `backups` to a safe place.** It is your way back to the original firmware. Never publish it: it belongs to the vendor.

## 3. Check that it types
Type a few words and turn the knob. Then set up wireless again; old pairings may be gone:

| Keys | What it does |
|---|---|
| hold Fn+Z, Fn+X or Fn+C for 3 seconds | pair Bluetooth device 1, 2 or 3 |
| hold Fn+V for 3 seconds, then unplug and replug the receiver | pair the 2.4 GHz receiver |
| Fn+Space | use the USB cable |

## 4. Start the app
1. In the app's folder, start **OpenZoomTKLToolbox.exe**. Keep the `_internal` folder next to it. It is not code-signed, so Windows may warn:
   *More info*, *Run anyway*.
2. It finds the keyboard by itself: at the top right it says **USB cable**. If not, open **Preferences**, **Connection** and press **Look for the keyboard again**.

## 5. Write the screen firmware
Read this whole step first: halfway through you take the top half of the keyboard off and put it back on.

1. In the app: **Preferences**, **Updates**, part **Screen**.
2. Press **Check for a new version**, then **Download and check**. Nothing has been changed yet.
3. Hold the button **Hold to write** until it starts. Leave the USB cable in.
4. When a large box with a countdown asks for it, **take the top half of the keyboard off**, so that the screen is disconnected.
5. **Put the top half back on**, within 2 minutes. (Later updates do not need this: the screen then restarts by itself.)
6. Wait for **Done**. With the original screen firmware this takes about an hour, because all of it is saved first; the writing itself about 3 minutes. Do not unplug the cable and do not close the app.

The app first saves the screen's original firmware in `OpenZoom\backups` in your user folder. **Keep that file too.** The app also takes the
radio data for the screen's Bluetooth from it; the last line after the write says whether it was found. Without it only the Bluetooth link
between the app and the screen is missing.

If it fails, the screen may stay dark. The module's own start-up program cannot be overwritten, so do steps 3 to 5 again.

## 6. Set up the screen
1. **Screen**, **Theme**: choose a design under **Preset**, then press **Send**. Large animated themes take up to about 2 minutes. *Milled (built in)* is the clock the screen shows without a theme.
2. **Screen**, **Pages**: switch on the pages you want (weather, system monitor, now playing, ...).
3. On the same page: type your city for the weather, and switch on live data, now playing and notifications as you like.
4. **Preferences**, **Startup**: *Start with Windows* keeps the clock, weather and live data up to date. They need the app running.
5. Without the cable: **Preferences**, **Connection**, **Pair with the screen**, with the cable still in. Follow the text there (hold both
   **Ctrl** and both **Shift** keys for 3 seconds). Then switch on **Use Bluetooth when the cable is not in**. Your PC needs Bluetooth.

Hold **Fn** and turn the knob to choose a page, press the knob to open it. All keys: [quick start](user-guide-quickstart.md).

## Later updates
**Preferences**, **Updates** does both: **Keyboard** first, then **Screen**. For the app itself, download the
new zip; your settings are kept.

## Going back
- **Keyboard:** flash the file from `backups`, see [Go back to the original firmware](flashing.md#go-back-to-the-original-firmware).
- **Screen:** the saved file can be written back with a command line tool from the source code, see [screen-update.md](screen-update.md).
