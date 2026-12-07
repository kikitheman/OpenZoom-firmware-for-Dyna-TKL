# Wire protocol specifications (radio module and screen module)

Purpose: a driver can be written from this page alone, without reading the current code.
Written from the project docs and the current firmware behaviour. Behaviour and data only.

Evidence tags used on every statement:
- **VERIFIED**: measured or seen working on the real keyboard (owner-tested or live capture).
- **ORIG**: how the original firmware behaves toward the modules. Inferred, not seen on the wire unless a line also says VERIFIED.
- **DESIGN**: a value chosen by OpenZoom (works in tests, not taken from the original firmware). Change freely.
- **UNKNOWN**: not known. Do not guess.

Credit: the Raw-HID frame layout comes from zoom-sync (MIT, Ossian Mapes and contributors).

---

## Part A. Radio module link (Bluetooth and 2.4 GHz)

One module serves Bluetooth (3 host profiles) and the 2.4 GHz dongle. The module runs its own
proprietary firmware. The keyboard MCU only sends text commands and HID report frames, and parses text events.
Never send `AT+OTA` or `AT+FTYRESET` (module update / factory reset). There is no raw AT passthrough.

### A.1 Physical layer
| Item | Value | Tag |
|---|---|---|
| UART | USART2, PA2 = MCU TX, PA3 = MCU RX, alternate function 7, pull-ups on | ORIG; works in OpenZoom: VERIFIED (owner-tested, basic) |
| Speed | 230400 baud | ORIG; VERIFIED in use |
| Frame format | 8 data bits, no parity, 1 stop bit | works in OpenZoom: VERIFIED. Not decoded from stock |
| Flow control | None. Only a soft pause event (A.5, `0x200`) | ORIG |
| Reset line | PC14, active low, push-pull output, idle high | ORIG |
| Extra GPIO (wake, status) | None found | ORIG |

The original firmware does not probe other baud rates. The older stock image probed 230400, 115200, 19200, 38400, 57600
with `AT`, then sent `AT+UART=230400`. A driver need not do this. If the module ever stops answering, probing is the fallback.

### A.2 Text framing
- A command is ASCII text followed by CR LF (`\r\n`).
- The module answers with lines ended by CR and/or LF. Treat either as a line end and skip empty lines. [ORIG]
- Success reply is a line containing `OK`. Failure is `ERROR<n>` (n in hex, meaning unknown). [ORIG]
- Some commands answer with a data line instead of `OK` (A.4 table).
- Maximum command length used: 31 characters. Maximum line length seen: under 96 characters. [DESIGN buffer sizes]
- Do not interleave an HID frame with a command that is waiting for its reply. Keep at least 10 ms between the last HID frame and a command. [DESIGN]

### A.3 Reset and start-up
1. Send `AT+RESET` (and open the UART). [ORIG]
2. Pulse PC14 low: stock 10 ms low, then 120 ms wait. [ORIG]
   OpenZoom uses: 20 ms after the command, 50 ms low, 250 ms wait after release. [DESIGN, works: VERIFIED]
3. The module prints `System is up` when it (re)boots. [ORIG]
4. Run the init script (A.4), then connect or pair the selected channel (A.6).
5. If `AT+VERSION?` gets no `+VERSION...` line, reset the module and start over. After 3 failures give up and
   retry after 30 s. [ORIG for "reset and start over"; the counts are DESIGN]
6. A `System is up` line more than 3 s after set-up finished means an unexpected reboot: run the whole start-up again. [DESIGN]

### A.4 AT commands used (current original-firmware behaviour)
All are sent with CR LF. "Tries x timeout" are DESIGN values from the OpenZoom driver; stock timing is 1000 ms per command in
the older image (ORIG).

Init script, in this order:

| Command | Reply expected | Notes | Tag |
|---|---|---|---|
| `AT` | `OK` | alive check, 3 tries, 1 s | ORIG |
| `AT+VERSION?` | line starting `+VERSION` | no reply = reset module (A.3) | ORIG |
| `AT+NAME=<text>` | `OK` | OpenZoom: `OpenZoom TKL`. Stock: `ZOOM TKL DYNA` | ORIG |
| `AT+AUTOIDLE=DISABLE` or `ENABLE` | `OK` | DISABLE while USB power or charging, else ENABLE | ORIG |
| `AT+IDLETIMES=600` | `OK` | idle time before the module idles itself. Stock value is a user setting (setting x 60 - 1, or 3600). Units not confirmed | ORIG / UNKNOWN units |
| `AT+VIDPID=5542C987` | `OK` | USB VID 0x5542, PID 0xC987 as 8 hex digits | ORIG |
| `AT+EVENT=00FF` | `OK` | enables event lines (A.5) | ORIG |
| `AT+MODULETYPE=09` | `OK` | meaning unknown | ORIG |
| `AT+KEYBOARD?` | `OK` | query only | ORIG |
| `AT+BATCHARGE=<n>` | `OK` | n = (charging ? 2 : 0) + (USB power ? 1 : 0). Resend whenever either changes | ORIG |
| `AT+BATSTATE?` | `+BATSTATE:a,b,c,d` then `OK` | see A.5 | ORIG |

The older stock image additionally sent `AT+UART=230400`, `AT+UART?`, `AT+NAME?`, `AT+AUTOIDLE?`, `AT+VIDPID?`,
`AT+AUTOEVENT=ENABLE` (ORIG). the current original version does not.

Other commands:

| Command | Purpose | Tag |
|---|---|---|
| `AT+KEYBOARD=<n>` | select host channel n: 1, 2, 3 = Bluetooth profiles, 5 = 2.4 GHz (4 unused) | ORIG |
| `AT+NAME=<text>` | name shown to the host. Per channel: `<base> BT1`, `BT2`, `BT3`. The 2.4 GHz channel sends the BT1 name (stock does the same) | ORIG |
| `AT+DISCOVER=2` | become discoverable / pair. Window about 120 s. Finished by a link event or the timeout | ORIG; the 120 s is likely, not measured |
| `AT+CONN=3` | reconnect to the last host. Finished by a link event or about 17 s timeout | ORIG |
| `AT+CONN?` | reply line `Connected` or `Disconnect` | ORIG |
| `AT+LEDPAGE?` | ask for host lock LEDs, answered by a `+LEDPAGE:` line | ORIG |
| `AT+RSSI?` | signal strength (not used by OpenZoom) | ORIG |
| `AT+DISCONN` | drop the link (before sleep) | ORIG |
| `AT+DEEPSLEEP` | module deep sleep. Wake = reset pulse + full start-up | ORIG |
| `AT+HID=...` | not a command in the normal sense: the Bluetooth report prefix (A.7) | ORIG |

Channel select sequence: `AT+KEYBOARD=<n>` (5 tries, 500 ms), `AT+NAME=<name>` (3 tries, 300 ms), then `AT+CONN=3` (reconnect)
or `AT+DISCOVER=2` (pair). [DESIGN counts; ORIG order]
In the older stock image the module host was chosen with `AT+SCH<n>`, `AT+DCH<n>`, `AT+CH<n>,a,b,c` first. the current original version ignores those,
so a new driver should not send them. [ORIG]

Power-dependent commands: when USB power or charging changes, resend `AT+AUTOIDLE=` and `AT+BATCHARGE=`. [ORIG]

### A.5 Events and data lines from the module
| Line | Meaning | Tag |
|---|---|---|
| `System is up` | module booted | ORIG |
| `+EVENT:<hex>` | link events, hex number, one bit each (below) | ORIG for the format. Meanings are inferred |
| `+BATSTATE:a,b,c,d` | b = battery percent (0..100, measured by the module), d = millivolts. a and c unknown | ORIG (b), UNKNOWN (a, c); d from thresholds 3500..4100 |
| `+LEDPAGE:<hex>` | host lock LEDs, low 5 bits, standard HID LED order assumed | ORIG format, order UNKNOWN |
| `+CONN: Connected` / `+CONN: Disconnect` | reply to `AT+CONN?`, followed by `OK`. Measured 2026-12-07 on hardware (the spec text only had the words; match them anywhere in the line) | MEASURED |
| `+DATA` with a length | host raw HID data for the vendor channel. Not implemented in OpenZoom. Separator ( `=` or `:` ) not settled | ORIG, UNKNOWN details |
| `OTA:02` | module is updating itself. Stock stays quiet 60 s | ORIG |
| `ERROR<n>` | command failed | ORIG |

Event bits (all inferred, none seen on the wire by us):
| Bit | Treated as |
|---|---|
| 0x01, 0x02, 0x08 | link down (0x02 probably advertising) |
| 0x04 | connected |
| 0x10 | link lost. Then send `AT+CONN=3` once |
| 0x20 | unknown, ignore |
| 0x40, 0x80 | module went idle: before the next HID frame send `AT`, wait up to 100 ms |
| 0x100 | idle over |
| 0x200 | module asks for a pause: hold HID frames 50 ms on Bluetooth, 20 ms on 2.4 GHz |

A connected/lost event within 800 ms after a channel switch belongs to the old link: ignore it. [DESIGN]
The link state shown or used by a driver: starting, down, connecting, pairing, up, asleep, no radio. [DESIGN]
Link works in practice (typing over Bluetooth and over 2.4 GHz with the original dongle): VERIFIED (owner-tested, basic).
Pairing, reconnect after sleep and long runs are not verified.

### A.6 Behaviour rules
- Tap of a mode key = switch to that host and reconnect. Hold 3 s = pair. [ORIG; owner key layout]
- A key press while disconnected asks for a reconnect (`AT+CONN=3`), at most every 2 s. Keys older than 5 s are dropped,
  then an all-keys-released state is sent. [DESIGN]
- If a connect event is missed, `AT+CONN?` after 1.5 s settles it. [DESIGN]
- After a link comes up, ask `AT+LEDPAGE?` about 150 ms later, and again about 150 ms after any frame containing Caps, Num or Scroll lock. [DESIGN]
- Refresh battery with `AT+BATSTATE?` every 60 s while in use or on USB power. [DESIGN]
- Before sleep: `AT+DISCONN` (2 tries, 300 ms), then `AT+DEEPSLEEP`. Only when nothing is queued. A new report or key wakes by the reset sequence. [ORIG order]

### A.7 HID report frames (MCU to module)
Frame bytes: `prefix | len | type | data[len-1] | 0x0D 0x0A`

| Field | Value |
|---|---|
| prefix | ASCII `HID=` for 2.4 GHz, ASCII `AT+HID=` for Bluetooth [ORIG] |
| len | one byte: count of bytes after it, up to and not including CR LF (type + data) [ORIG] |
| type | report id OR 0x80 (always) OR 0x40 (if charging) OR 0x20 (if USB power present) [ORIG] |
| data | report body, below |

| Report | id | data bytes | Layout | Tag |
|---|---|---|---|---|
| Keyboard | 1 | 7 | modifiers, 6 key codes | ORIG; works: VERIFIED |
| Consumer | 2 | 6 | usage 16-bit little endian, then 4 zero bytes | ORIG; not individually tested |
| System control | 3 | 1 | usage low byte | ORIG |
| Mouse | 5 | 7 | buttons, X 16-bit LE, Y 16-bit LE, wheel, pan | ORIG |
| NKRO | 6 | 14 | modifiers, then 13 bytes of bitmap for usages 0x00 to 0x67 | ORIG |
| Raw HID reply | 0x14 | n | answer to a `+DATA` line | ORIG, not implemented |

Notes:
- Higher key usages than 0x67 do not fit the NKRO bitmap. OpenZoom sends them in an extra 6-key report. Whether hosts merge both is untested. [DESIGN, UNKNOWN effect]
- No `OK` is expected after a frame. Stock queues up to 10. OpenZoom queues 32 and spaces frames 5 ms (Bluetooth) or 2 ms (2.4 GHz). [DESIGN]
- On a full queue, drop the oldest frame that a later frame of the same type replaces. Never drop the last frame of a type (keys could stick). [DESIGN]
- Keyboard reports use the prefix of the active channel only. Change prefix when the channel changes. [ORIG]

---

## Part B. Screen module link

The screen is a separate module with its own MCU and firmware. The keyboard MCU sends short framed commands.
The module draws clock, weather, menus, themes and uploaded images itself.

### B.1 Physical layer
| Item | Value | Tag |
|---|---|---|
| UART | UART5 (USART5), PB6 = MCU TX (AF8), PB4 = MCU RX (AF10), no pin swap, pull-ups on both | VERIFIED (screen answers) |
| Speed and format | **115200 baud, 8N1** | VERIFIED. 230400 in older notes is wrong |
| Select pins | PA4, PA11, PC15 as plain outputs. Role unknown (look like SPI chip selects) | see B.2 |
| USB power sense | PA9 high = USB power present (used to pick the pin set) | VERIFIED in use |

### B.2 Control pins (must be set before the screen answers)
| Power source | PA4 | PA11 | PC15 | Tag |
|---|---|---|---|---|
| USB present (PA9 high) | high | high | high | VERIFIED |
| Battery (PA9 low) | low | low | high | VERIFIED. PA4 or PA11 high on battery reset the keyboard after 10 to 20 s |

On a change between the two sets, write the new levels and restart the boot sequence (B.4).
With no pin high the screen gets no traffic (VERIFIED: survives but is silent).
Unknown: what these pins really do, and which module pulls the keyboard reset line (B.7).

### B.3 Frame format (both directions)
```
byte 0      0xA5                       start
byte 1      cmd
byte 2      length high byte           payload length, big endian
byte 3      length low byte
bytes 4..   payload (length bytes), length at most 506
last byte   ~(cmd + len_hi + len_lo + all payload bytes)   one's complement of the 8-bit sum
```
Total frame size = length + 5 (at most 511). VERIFIED (screen accepts frames, status and poll work).

Receiver rules: discard bytes until `0xA5`. Read the 4-byte head. If length > 506, restart. Wait for length + 5 bytes, then
check the checksum; on a mismatch drop the frame silently. Drop a half-received frame if no byte arrives for 50 ms. [DESIGN]
The screen sends frames on its own, about one every 2 s once running (VERIFIED). Their payload meaning is UNKNOWN.

### B.4 Commands from the keyboard
| Cmd | Payload | Meaning | Tag |
|---|---|---|---|
| 0x31 | `00` | poll / ready check. Retry once after 200 ms if no reply (2 tries total). A reply frame with 2 or more payload bytes ends the polling | ORIG (retry); poll works: VERIFIED |
| 0x32 | `00 01` | screen on. Also used as wake | VERIFIED |
| 0x32 | `00 02` | screen off | VERIFIED (Fn+Del toggles) |
| 0x32 | `00 04` | deep off | ORIG, not tested |
| 0x35 | 22 bytes | status block (B.5) | ORIG; accepted, effect on screen not verified |
| 0x39 | `00 n` | menu navigation, n = 1 to 4 | VERIFIED that knob menu works. Names of n below |
| 0x3A | prefix byte + 16-bit BE | unknown | ORIG, not understood |
| 0x33 (screen to MCU) | value 1 or 2 | on stock changes an MCU setting. Not handled by OpenZoom | ORIG, M |

Navigation n: 1 and 2 are the two paging/scroll directions, 3 = enter, 4 = return. OpenZoom calls 1 "up" and 2 "down"
(knob counter-clockwise = 1, clockwise = 2). Stock keycode mapping: Fn+PgDn sends 1, Fn+PgUp sends 2, Fn+Enter sends 3,
Fn+RShift+Enter sends 4 [ORIG]. Which direction is "next page" on screen: UNKNOWN (OpenZoom's up/down label may be reversed).

Other commands exist for the Raw-HID side (B.6): 0x34 restart screen, 0x38 date and time, 0xFB info query, 0xFC media upload,
0xFD theme, 0xFE weather, 0xFF system info. Payload layouts for these are in the zoom-sync source (MIT); not re-derived here.
Whether the keyboard MCU sends any of these on its own: UNKNOWN (stock only forwards from USB, ORIG).

### B.5 Boot and wake sequences
Boot (after the pins in B.2 are set, and after any pin-set change):
1. Wait 100 ms. Send `32 00 01`.
2. Wait 200 ms. Send `32 00 01` again (the "on" step), then send poll `31 00`. Mark ready.
3. Poll retries as B.4. The status block is only sent while the screen is marked on and ready.
Stock uses the same bytes for "wake" and "on". [ORIG; sequence works on USB: VERIFIED]

Wake after power-source change to battery (VERIFIED needed): after the cable is pulled the screen goes dark by itself although
it keeps answering. Repeat wake (poll + `32 00 01`) at 300, 600, 1000, 1500, 2500 and 4000 ms after the unplug, unless the
user turned the screen off. Reset the counter when USB power returns. [VERIFIED effect; times are DESIGN]

User off (Fn+Del): send `32 00 02` and remember the user choice across sleep and wake. On: wake + on.
Sleep of keyboard (USB suspend or battery idle): send `32 00 02`. Resume: wake + on, unless user-off. [DESIGN]

### B.6 Status block (cmd 0x35, 22 bytes)
Offsets are payload indexes from 0. Check every 200 ms. Send when it changed, and repeat every 2 s. [DESIGN rates, stock: when it changes and periodically]

| Offset | Meaning | Tag |
|---|---|---|
| 0 to 8 | not seen in use, zero in OpenZoom | UNKNOWN |
| 9 to 12 | two 16-bit big-endian values | UNKNOWN |
| 13 | charge state: 0 = on battery, 1 = USB power and not charging (full), 2 = charging | ORIG (inferred) |
| 14 | battery percent 0 to 100 (stock shows 100 when state is 1) | ORIG (inferred) |
| 15 | 1 or 2, probably Windows / Mac mode. OpenZoom sends 1 | ORIG (inferred) |
| 16 | connection: 1, 2, 3 = Bluetooth profile, 4 = 2.4 GHz, 5 = USB | ORIG (inferred) |
| 17 | a mode index + 1. OpenZoom sends highest active layer + 1 | UNKNOWN meaning |
| 18, 19 | not seen in use | UNKNOWN |
| 20, 21 | flags, probably lock indicators (Caps etc.) | ORIG (inferred) |

What the screen shows for these bytes is NOT verified. README states the screen does not update from status data.
Telling the screen "USB power, 100 %" while on battery changed nothing visible (VERIFIED, lcd.md).

### B.7 Reset-line behaviour (open)
On battery, if the screen stays dark after unplug, the keyboard reset line is pulled about 10 s later and held until the cable
returns. Which part pulls it is UNKNOWN. Plugging the cable in resets the keyboard once or twice (VERIFIED, owner thinks stock too).

### B.8 Raw-HID passthrough (USB host to screen)
The Raw HID interface (usage page 0xFF60, usage 0x61) carries 32-byte reports. zoom-sync and the vendor web page use it.
The keyboard unwraps a report and forwards the inner A5 frame to the screen unchanged.

Host report (32 bytes):
| Byte | Meaning |
|---|---|
| 0 | `0x1C` report marker |
| 1 | bits 0 to 6 = type (2 or 3). Bit 7 = more fragments follow |
| 2, 3 | offset of this fragment in the frame, little endian |
| 4 | not used by the firmware (zero). zoom-sync layout does not name it |
| 5 | fragment length, 1 to 24 |
| 6, 7 | CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF, no reflection, no final xor), little endian, computed over all 32 bytes with bytes 6 and 7 set to zero |
| 8 to 31 | up to 24 bytes of the A5 frame |

Rules (ORIG for the format, VERIFIED for the ACK bytes captured on stock, firmware passthrough NOT yet verified with zoom-sync on OpenZoom):
- Reassemble fragments by offset into a buffer of up to 511 bytes. When a fragment without the "more" bit arrives, the frame is complete.
- The frame must start with `0xA5`. Type 2: send the bytes unchanged. Type 3: the host may leave out the checksum; recompute it from
  the length field and send length + 5 bytes.
- Bad CRC: no reply at all (stock behaviour, VERIFIED on stock).
- Every host report with a good CRC is acknowledged with a 32-byte report: byte 0 = `0x1C`, byte 1 = (host byte 1 AND 0xC0) OR 1 for success, or OR 0
  for failure, other bytes zero, CRC in bytes 6 and 7. A success ACK is `1c 01 00 00 00 00 eb 24 ...` [VERIFIED on stock via USB capture].
- Replies: for 1000 ms after the last accepted fragment, every complete screen frame (except poll replies, cmd 0x31) is sent back to
  the host in 0x1C reports using the same layout (byte 1 = last host type, bit 7 = more, offset, fragment length, CRC, up to 24 bytes). [ORIG]
- Media upload (cmd 0xFC) replies on stock look different: `0xBA | n | frame bytes` (n up to 30, no CRC). zoom-sync, as read, accepts only the
  0x1C form, so stock uploads may time out in zoom-sync. [UNVERIFIED]. OpenZoom sends the 0xBA report and then a 0x1C copy.
- Host reports starting `0xBA` are also accepted by stock but go to a different peripheral object, not shown to be the screen. Not implemented. [ORIG]
- Report ids 0x1C and 0xBA do not collide with VIA command ids. In OpenZoom the VIA raw channel and this passthrough share the interface.

Info query (cmd 0xFB, payload `00`) on stock returns a 10-byte payload; zoom-sync calls it a MAC. No valid address could be read from it,
meaning UNKNOWN (VERIFIED the reply exists).

### B.9 Not part of this link
The vendor phone app talks to the screen module over its own BLE radio with a different outer packet (`88 00 00 | length | xor | payload`,
GATT service `1f40eaf8-aab4-14a3-f1ba-f61f35cddbaa`). It never goes through the keyboard MCU and needs nothing from this firmware. [ORIG, untested here]
