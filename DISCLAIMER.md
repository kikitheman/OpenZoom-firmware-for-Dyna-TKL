# Disclaimer: no warranty, use at your own risk

OpenZoom (the firmware, the PC app, the flasher and all documentation in this project) is provided **"as is", free of
charge, without warranty of any kind**, either express or implied, including but not limited to the implied warranties of
merchantability, fitness for a particular purpose and non-infringement. The author(s) and contributors do not promise that it
works on your keyboard, that it is free of errors, or that it will not damage your keyboard, your data or your computer.

Flashing firmware can leave a keyboard unusable until it is recovered. **You use this project entirely at your own risk.**
To the extent allowed by law, the author(s) and contributors are not liable for any damage, loss, or other claim that arises
from using, flashing or being unable to use this project. This notice adds to, and does not replace, the warranty disclaimer
and limitation of liability in the project licence (GNU GPL-3.0-or-later, sections 15 and 16, see [LICENSE](LICENSE)).

OpenZoom is an independent community project. It is **not made, approved or supported by Meletrix**, and using it may void
your keyboard's warranty. Do not contact the vendor for support with OpenZoom.

## If something goes wrong

1. Do not panic: the keyboard's built-in ROM bootloader cannot be overwritten, so in most cases the keyboard can still be
   recovered by putting it into DFU mode (Left Shift + Right Shift + B, or the DFU button under the PCB while plugging in the
   cable).
2. Follow the recovery procedure in [docs/flashing.md](docs/flashing.md) ("Keyboard seems dead" and "Go back to the original
   firmware").
3. **Flash the stock (original) firmware provided by the vendor**, either from the backup of your own keyboard that you made
   before flashing, or from the vendor's official firmware download for your keyboard model. This project does not distribute
   or link the vendor's firmware. Use only files meant for the Zoom TKL Dyna and follow the vendor's instructions.
4. If you still cannot recover the keyboard, ask in this project's issue tracker; help is best effort and without any
   guarantee.
