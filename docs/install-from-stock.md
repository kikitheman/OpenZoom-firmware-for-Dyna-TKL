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
   - `OpenZoom-TKL-Dyna-<version>-windows-flasher.zip`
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
2. Open **Keyboard**. If it does not say it is connected, press **Connect / refresh**.

## 5. Write the screen firmware
Read this whole step first: halfway through you take the top half of the keyboard off and put it back on.

1. In the app: **Keyboard**, tab **Firmware update**, card **Screen firmware** (or **Screen Theme**, **Update screen firmware...**).
2. Press **Check for a new version**, then **Download and check**. Nothing has been changed yet.
3. **Remove the top half of the keyboard**, so that the screen is disconnected. Leave the USB cable in.
4. Hold the button **Write screen firmware** until it starts.
5. When the page asks for it, **put the top half back on**, within 2 minutes.
6. Wait for **Done**, about 3 minutes. Do not unplug the cable and do not close the app.

The app first saves the screen's original firmware in `OpenZoom\backups` in your user folder. **Keep that file too.** The app also takes the
radio data for the screen's Bluetooth from it; the last line after the write says whether it was found. Without it only the Bluetooth link
between the app and the screen is missing.

If it fails, the screen may stay dark. The module's own start-up program cannot be overwritten, so do step 5 again.

## 6. Set up the screen
1. **Screen Theme**: choose a design under **Preset**, then press **Send theme to screen**. Large animated themes take up to 3.5 minutes.
2. **Screen Theme, Pages on the screen**: switch on the pages you want (weather, system monitor, now playing, ...).
3. **Screen**: type your city for the weather, and switch on live PC data, now playing and notifications as you like.
4. **Settings**: *Start with Windows* keeps the clock, weather and live data up to date. They need the app running.
5. Without the cable: **Screen Theme**, card **Keyboard screen**, **Pair over Bluetooth**, with the cable still in. Follow the text there (hold both
   **Ctrl** and both **Shift** keys for 3 seconds). Then switch on **Use Bluetooth when the cable is not connected**. Your PC needs Bluetooth.

Turn the knob while holding **Ctrl** to change pages. All keys: [quick start](user-guide-quickstart.md).

## Later updates
**Keyboard**, tab **Firmware update** does both: card **Keyboard firmware** first, then **Screen firmware**. For the app itself, download the
new zip; your settings are kept.

## Going back
- **Keyboard:** flash the file from `backups`, see [Go back to the original firmware](flashing.md#go-back-to-the-original-firmware).
- **Screen:** the saved file can be written back with a command line tool from the source code, see [screen-update.md](screen-update.md).
