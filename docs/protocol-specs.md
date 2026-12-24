# Wire protocols: radio module and screen module

Purpose: a driver can be written from this page without reading the OpenZoom code. Behaviour and data only.

Tags on statements:
- **VERIFIED**: works on the real keyboard with the OpenZoom driver, or was seen in a live capture (owner-tested, basic).
- **DESIGN**: a value chosen by OpenZoom. Works in tests; change freely.
- **INFERRED**: reasoned from behaviour, not confirmed.
- **UNKNOWN**: not known. Do not guess.

Credit: the Raw HID frame layout for the screen comes from zoom-sync (MIT, Ossian Mapes).

---

## Part A. Radio module (Bluetooth and 2.4 GHz)

One module serves Bluetooth (3 host profiles) and the 2.4 GHz receiver. The module runs its own proprietary firmware. The
keyboard MCU sends text commands and HID report frames, and parses text events.
**Never send `AT+OTA` or `AT+FTYRESET`** (module update and factory reset). OpenZoom has no raw AT passthrough.

### A.1 Physical layer
| Item | Value | Tag |
|---|---|---|
| UART | USART2, PA2 = MCU TX, PA3 = MCU RX, alternate function 7, pull-ups on | VERIFIED |
| Speed, format | 230400 baud, 8N1 | VERIFIED |
| Flow control | None; the module can ask for a pause by event (A.5, bit `0x200`) | INFERRED |
| Reset line | PC14, active low, push-pull, idle high | VERIFIED |
| Other GPIO (wake, status) | None known | UNKNOWN |

### A.2 Text framing
- A command is ASCII text followed by CR LF.
- The module answers with lines ended by CR and/or LF. Treat either as a line end and skip empty lines.
- Success: a line containing `OK`. Failure: `ERROR<n>` (n in hex, meaning unknown). Some commands answer with a data line
  first (A.4).
- Do not interleave an HID frame with a command that waits for its reply. OpenZoom keeps at least 10 ms between the last HID
  frame and a command. [DESIGN]
- Buffer sizes in OpenZoom: commands up to 31 characters, lines under 96 characters. [DESIGN]

### A.3 Reset and start-up
1. Send `AT+RESET`, then pulse PC14 low. OpenZoom: 20 ms after the command, 50 ms low, 250 ms wait after release. [DESIGN, VERIFIED to work]
2. The module prints `System is up` when it (re)boots.
3. Run the init script (A.4), then connect or pair the selected channel (A.6).
4. If `AT+VERSION?` gets no `+VERSION...` line, reset the module and start over; after 3 failures wait 30 s and retry. [DESIGN]
5. A `System is up` line more than 3 s after set-up finished means an unexpected reboot: run the whole start-up again. [DESIGN]
6. Clear the UART break and error interrupt enables after starting the serial driver, or a break on the line can lock up the
   main loop (see [investigation-sleep-reset.md](investigation-sleep-reset.md)). [VERIFIED]

### A.4 AT commands
All are sent with CR LF. Retry counts and timeouts are OpenZoom design values.

Init script, in order:

| Command | Reply | Notes | Tag |
|---|---|---|---|
| `AT` | `OK` | alive check, 3 tries, 1 s | VERIFIED |
| `AT+VERSION?` | line starting `+VERSION` | no reply = reset the module | VERIFIED |
| `AT+NAME=<text>` | `OK` | OpenZoom sends `OpenZoom TKL` | VERIFIED |
| `AT+AUTOIDLE=DISABLE` or `ENABLE` | `OK` | DISABLE while USB power or charging, else ENABLE | VERIFIED (accepted); effect on current not measured |
| `AT+IDLETIMES=600` | `OK` | idle time before the module idles itself; unit not confirmed | VERIFIED (accepted); unit UNKNOWN |
| `AT+VIDPID=5542C987` | `OK` | USB VID and PID as 8 hex digits | VERIFIED (accepted) |
| `AT+EVENT=00FF` | `OK` | enables event lines (A.5) | VERIFIED |
| `AT+MODULETYPE=09` | `OK` | meaning unknown | UNKNOWN |
| `AT+KEYBOARD?` | `OK` | query only | VERIFIED |
| `AT+BATCHARGE=<n>` | `OK` | n = (charging ? 2 : 0) + (USB power ? 1 : 0); resend whenever either changes | VERIFIED (accepted) |
| `AT+BATSTATE?` | `+BATSTATE:a,b,c,d` then `OK` | see A.5 | VERIFIED |

Other commands:

| Command | Purpose | Tag |
|---|---|---|
| `AT+KEYBOARD=<n>` | select host channel n: 1, 2, 3 = Bluetooth profiles, 5 = 2.4 GHz | VERIFIED |
| `AT+NAME=<text>` | name shown to the host: `<base> BT1`, `BT2`, `BT3`; the 2.4 GHz channel uses the BT1 name | VERIFIED |
| `AT+DISCOVER=2` | become discoverable (pair). Window about 120 s, ended by a link event or the timeout | VERIFIED to start pairing; the 120 s is not measured |
| `AT+CONN=3` | reconnect to the last host; ends with a link event or after about 17 s | VERIFIED |
| `AT+CONN?` | reply `+CONN: Connected` or `+CONN: Disconnect`, then `OK`. Match the words anywhere in the line | VERIFIED (measured) |
| `AT+LEDPAGE?` | host lock LEDs, answered by a `+LEDPAGE:` line | VERIFIED |
| `AT+DISCONN` | drop the link (before sleep) | VERIFIED |
| `AT+DEEPSLEEP` | module deep sleep; wake = reset pulse plus full start-up | VERIFIED |
| `AT+RSSI?` | signal strength; not used by OpenZoom | INFERRED |

Channel select sequence: `AT+KEYBOARD=<n>` (5 tries, 500 ms), `AT+NAME=<name>` (3 tries, 300 ms), then `AT+CONN=3`
(reconnect) or `AT+DISCOVER=2` (pair). [DESIGN counts]

### A.5 Events and data lines from the module
| Line | Meaning | Tag |
|---|---|---|
| `System is up` | module booted | VERIFIED |
| `+EVENT:<hex>` | link events, one bit each (below) | format VERIFIED; bit meanings INFERRED |
| `+BATSTATE:a,b,c,d` | b = battery percent 0 to 100 (the module measures it), d = millivolts. a and c unknown | b VERIFIED; a, c UNKNOWN |
| `+LEDPAGE:<hex>` | host lock LEDs, low 5 bits, standard HID LED order | VERIFIED for Caps Lock |
| `+CONN: Connected` / `+CONN: Disconnect` | reply to `AT+CONN?` | VERIFIED |
| `ERROR<n>` | command failed | VERIFIED |

Event bits (inferred): 0x01, 0x02, 0x08 link down; 0x04 connected; 0x10 link lost (then send `AT+CONN=3` once); 0x20 ignore;
0x40 and 0x80 the module went idle (before the next HID frame send `AT` and wait up to 100 ms); 0x100 idle over; 0x200 the
module asks for a pause (hold HID frames 50 ms on Bluetooth, 20 ms on 2.4 GHz). A connected or lost event within 800 ms
after a channel switch belongs to the old link: ignore it. [DESIGN]

Typing over Bluetooth and over 2.4 GHz with the original receiver: VERIFIED (basic). Reconnect after sleep and long runs are
not verified.

### A.6 Behaviour rules (OpenZoom)
- Tap of a mode key = switch to that host and reconnect. Hold 3 s = pair.
- A key press while disconnected asks for a reconnect (`AT+CONN=3`), at most every 2 s. Keys older than 5 s are dropped and an
  all-keys-released frame is sent. [DESIGN]
- If a connect event is missed, `AT+CONN?` after 1.5 s settles it. [DESIGN]
- While a pairing window is open `AT+CONN?` is not polled; if the link is lost while pairing, ask for one reconnect.
- After a link comes up, ask `AT+LEDPAGE?` about 150 ms later, and again about 150 ms after any frame that contains Caps,
  Num or Scroll lock. [DESIGN]
- Refresh the battery with `AT+BATSTATE?` every 60 s while in use or on USB power. [DESIGN]
- Before sleep: `AT+DISCONN` (2 tries, 300 ms), then `AT+DEEPSLEEP`, only when nothing is queued. A new report or key wakes the
  module with the reset sequence.

### A.7 HID report frames (MCU to module)
Frame bytes: `prefix | len | type | data[len-1] | 0x0D 0x0A`

| Field | Value |
|---|---|
| prefix | ASCII `HID=` for 2.4 GHz, ASCII `AT+HID=` for Bluetooth. Use the prefix of the active channel |
| len | one byte: number of bytes after it, not counting CR LF (type + data) |
| type | report id OR 0x80 (always) OR 0x40 (if charging) OR 0x20 (if USB power present) |

| Report | id | data | Layout | Tag |
|---|---|---|---|---|
| Keyboard | 1 | 7 | modifiers, 6 key codes | VERIFIED |
| Consumer | 2 | 6 | usage 16-bit little endian, then 4 zero bytes | INFERRED (media keys not individually tested) |
| System control | 3 | 1 | usage low byte | INFERRED |
| Mouse | 5 | 7 | buttons, X 16-bit LE, Y 16-bit LE, wheel, pan | INFERRED |
| NKRO | 6 | 14 | modifiers, then a 13-byte bitmap for usages 0x00 to 0x67 | VERIFIED to be accepted; 7+ keys over the air not tested |

- Key usages above 0x67 do not fit the NKRO bitmap; OpenZoom sends them in an extra 6-key report. Whether hosts merge both is
  untested. [DESIGN]
- No `OK` follows a frame. OpenZoom queues 32 frames and spaces them 5 ms (Bluetooth) or 2 ms (2.4 GHz). [DESIGN, not module limits]
- On a full queue, drop the oldest frame that a later frame of the same type replaces. Never drop the last frame of a type
  (keys could stick). [DESIGN]

---

## Part B. Screen module

The screen is a separate module with its own MCU and firmware. The keyboard MCU sends short framed commands. The module
draws the clock, weather, system info, menus, themes and uploaded images itself.

### B.1 Physical layer
| Item | Value | Tag |
|---|---|---|
| UART | UART5, PB6 = MCU TX (AF8), PB4 = MCU RX (AF10), no swap, pull-ups on | VERIFIED |
| Speed, format | 115200 baud, 8N1 | VERIFIED |
| Control pins | PA4, PA11, PC15 as plain outputs; role unknown (they look like SPI chip selects) | VERIFIED that the screen answers only while they are high |
| USB power sense | PA9 high = USB power present | VERIFIED |

All three control pins are driven high on USB power and on battery in the current build (`ZD_CLEAN_BATTERY_PINS 0x7`). Earlier
tests that drove only PC15 high on battery worked as well; the pin levels were not the cause of the screen-off reset
([investigation-sleep-reset.md](investigation-sleep-reset.md)). With no pin high the screen gets no traffic (it stays silent).

### B.2 Frame format (both directions)
```
byte 0      0xA5                       start
byte 1      cmd
byte 2      length high byte           payload length, big endian
byte 3      length low byte
bytes 4..   payload (length bytes), length at most 506
last byte   ~(cmd + len_hi + len_lo + all payload bytes)   one's complement of the 8-bit sum
```
Total frame = length + 5 bytes (at most 511). VERIFIED (the module accepts frames; status, poll and navigation work).

Receiver rules (DESIGN): discard bytes until `0xA5`; read the 4-byte head; if length > 506 restart; wait for length + 5
bytes and check the checksum, dropping a bad frame silently; drop a half frame if no byte arrives for 50 ms.
The module sends frames on its own about every 2 s once running (VERIFIED); their payload meaning is UNKNOWN.

### B.3 Commands from the keyboard
| Cmd | Payload | Meaning | Tag |
|---|---|---|---|
| 0x31 | `00` | poll / ready check; retry once after 200 ms if no reply | VERIFIED |
| 0x32 | `00 01` | screen on (also used as wake) | VERIFIED |
| 0x32 | `00 02` | screen off | VERIFIED (Fn+Del) |
| 0x32 | `00 04` | "deep off"; tried once and made the reset problem look worse (later found to be unrelated); not used | UNKNOWN effect |
| 0x35 | 22 bytes | status block (B.5) | accepted; what the screen shows is not verified in detail |
| 0x39 | `00 n` | navigation: n = 1 up, 2 down, 3 select, 4 back (VERIFIED); 5 = home at once, our own addition | built |

Navigation n: 1 and 2 are the two scroll directions, 3 = select, 4 = back. OpenZoom sends 1 for knob counter-clockwise
and Fn+PgDn, 2 for clockwise and Fn+PgUp, 3 for select, 4 for back. Which one is "next page" on screen is not recorded.

Commands that only the Raw HID side uses (B.6): 0x34 restart the screen module, 0x38 date and time, 0xFB info query,
0xFC media upload, 0xFD theme, 0xFE weather, 0xFF system info. Payload layouts are in the zoom-sync source (MIT); the
OpenZoom PC app implements 0x38, 0xFE and 0xFF ([pc-app/README.md](../pc-app/README.md)). The keyboard itself sends
0x38 and 0xFE from saved copies (time and weather) after a restart. Do not send unknown command bytes: some may start a
module update.

### B.4 Boot and wake sequences (DESIGN, VERIFIED on USB and battery)
Boot, after the control pins are set:
1. Wait 100 ms, send `32 00 01`.
2. Wait 200 ms, send `32 00 01` again, then the poll `31 00`. Mark ready.
3. The status block is only sent while the screen is marked on and ready.

After the cable is pulled the screen goes dark by itself although it keeps answering. Repeat the wake (poll plus `32 00 01`)
at 300, 600, 1000, 1500, 2500 and 4000 ms after the unplug unless the user turned the screen off; reset the sequence when
USB power returns.

User off (Fn+Del): send `32 00 02` and remember the choice across sleep and wake. On: wake plus on.
Keyboard sleep (USB suspend or battery idle): send `32 00 02`; resume: wake plus on, unless user-off.

### B.5 Status block (cmd 0x35, 22 bytes)
Offsets are payload indexes from 0. OpenZoom checks every 200 ms, sends when it changed and repeats every 2 s. [DESIGN]
All offsets below are INFERRED; the module accepts the frame, and telling it "USB power, 100 %" while on battery changed
nothing visible, so what is drawn from each field is not verified.

| Offset | Meaning |
|---|---|
| 0 to 8 | zero in OpenZoom |
| 9 to 12 | two 16-bit big-endian values, meaning unknown |
| 13 | charge state: 0 battery, 1 USB power and not charging (full), 2 charging |
| 14 | battery percent 0 to 100 |
| 15 | 1 or 2, probably Windows / Mac layout (OpenZoom sends 1, or 2 when the Mac layout is set) |
| 16 | connection: 1, 2, 3 = Bluetooth profile, 4 = 2.4 GHz, 5 = USB |
| 17 | a mode index + 1 (OpenZoom sends highest active layer + 1), meaning unknown |
| 18 | OpenZoom: host lock LEDs (QMK led_t: bit 0 Num, bit 1 Caps, bit 2 Scroll Lock), read by the OpenZoom screen firmware. The stock screen firmware does not read bytes 18 and 19 (VERIFIED in its status handler, which reads 9 to 17, 20 and 21) |
| 19 | unknown, not read by the stock screen firmware |
| 20, 21 | flags, probably lock indicators |

### B.6 Raw HID passthrough (USB host to screen)
The Raw HID interface (usage page 0xFF60, usage 0x61) carries 32-byte reports. zoom-sync and the OpenZoom PC app use it. The
keyboard unwraps a report and forwards the inner A5 frame to the screen unchanged. The firmware side is **not** verified with
zoom-sync itself; the PC app's weather and time frames use it.

Host report (32 bytes):
| Byte | Meaning |
|---|---|
| 0 | `0x1C` report marker |
| 1 | bits 0 to 6 = type (2 or 3), bit 7 = more fragments follow |
| 2, 3 | offset of this fragment in the frame, little endian |
| 4 | zero |
| 5 | fragment length, 1 to 24 |
| 6, 7 | CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF, no reflection, no final xor), little endian, computed over all 32 bytes with bytes 6 and 7 set to zero |
| 8 to 31 | up to 24 bytes of the A5 frame |

Rules (OpenZoom):
- Reassemble fragments by offset into a buffer of up to 511 bytes; a fragment without the "more" bit completes the frame.
- The frame must start with `0xA5`. Type 2: send unchanged. Type 3: the host may leave out the checksum; recompute it from the
  length field and send length + 5 bytes.
- Bad CRC: no reply at all.
- Every host report with a good CRC is acknowledged with a 32-byte report: byte 0 = `0x1C`, byte 1 = (host byte 1 AND 0xC0)
  OR 1 for success (OR 0 for failure), CRC in bytes 6 and 7. A success ACK looks like `1c 01 00 00 00 00 eb 24 ...`
  (captured over USB on the original firmware).
- For 1000 ms after the last accepted fragment, every complete screen frame (except poll replies, cmd 0x31) is sent back to the
  host in 0x1C reports with the same layout.
- The info query (cmd 0xFB, payload `00`) returns a 10-byte payload, `fe 07 <5 address bytes> 00 00 <version>`. The five
  bytes match the screen module's BLE address; the unit tested reports version 14.
- The OpenZoom VIA channel and this passthrough share the interface; report ids 0x1C and 0x2A (per-key colours) do not collide
  with VIA command ids. Report id 0x2B (audio level for the audio effects, `zd_audio.h`) does not either: sub 0 is the info
  query, sub 1 sets the level (0..255), and the level is forgotten after 1 s without a new one. Built, not hardware-tested.

### B.6a OpenZoom screen firmware: animation upload (commands 0x60 to 0x63)
Only for the OpenZoom screen firmware, which answers the info query 0xFB with `FE 07 'O' 'Z' 'S' 'C' 'R' 00 00 <version>`.
Format and commands: [screen-animation-format.md](screen-animation-format.md). The stock screen firmware has no case for
0x60 to 0x63 in its frame handler. The keyboard forwards them like any other frame; no keyboard change was needed.

### B.7 Image upload
Uploading images over this UART path does not work on the tested unit ([investigation-usb-upload.md](investigation-usb-upload.md)).
Upload goes over the screen module's own Bluetooth LE radio instead. That protocol (GATT service
`1f40eaf8-aab4-14a3-f1ba-f61f35cddbaa`, write `1f400001`, notify `1f400002`, GIF data `1f400003`; outer packet
`88 00 00 | length | XOR | payload`) never passes through the keyboard MCU and is implemented in `tools/zoom_ble_upload.py`
and the PC app. See [lcd.md](lcd.md).

## Screen module over Bluetooth: date and time (observed 2026-12-08)

Seen on the wire between the phone app and the screen module's own BLE link (command characteristic `1f400001-...`), then confirmed by sending it from the PC (owner: screen showed the new time). Frame: `88 00 00 | length (4 bytes, big endian) | xor of payload | payload`, payload = `04 01 <year hi> <year lo> <month> <day> <hour> <minute> <second>` (local time). Reply on the notify characteristic: `88 00 00 00 00 00 05 01 07 02 01 04 01`. `tools/zoom_ble_upload.py sync-time` sends it. No weather command was seen: the phone app did not show or send weather in that capture, so weather has no known Bluetooth path (USB only). STOCK (observed), VERIFIED on hardware.
