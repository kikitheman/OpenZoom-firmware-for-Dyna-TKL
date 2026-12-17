# Screen module: the Bluetooth radio, the stock security hole, and a secure wireless link (investigation and design, 2026-12-17)

**Status: investigation and design. Written without any hardware access. No radio code exists in our screen firmware and nothing here has run on a module.**
What was built is only the part that can be tested on a PC: the frame format, authentication and replay protection in Python
(`pc-app/openzoom_app/wireless_proto.py`) and in C (`firmware/screen/app/wireless_auth.h`), with tests that prove the two agree.
They are not used by `screen.c` or by the app. Do not read anything below as "wireless works".

Tags: **V** verified in our own analysis (stock firmware and boot ROM decompile, the owner's earlier hardware results, our code) · **S** read in the
FR800x SDK headers or sample sources (addresses, layouts and call names only; no SDK code or text is used) · **I** inference · **U** unknown.
The SDK, the stock firmware and the ROM stay private and uncommitted; only facts and our own wording are written here. The SDK declares no licence.
Related: `investigation-screen-firmware.md` (module, boot ROM, recovery), `screen-ram-clock.md` (RAM), `screen-psram.md`, `screen-themes.md`.

## 1. What the stock firmware exposes over Bluetooth, and the hole

| Finding | Tag |
|---|---|
| The module advertises as **ZOOM TKL DYNA**; the PC app finds it by that name or by the vendor service UUID in the advertisement (`ble.py` `find_device`) | V (the app works with it) |
| Address: the module's own efuse MAC, reversed into the stack's address bytes at start-up; stable | V |
| Stack set-up in the stock start-up: MTU up to 251 (`ble_stack_configure`), one bond manager with flash records at 0xFFD000 to 0xFFF000, then the SDK sample peripheral set-up that registers two services | V |
| Security parameters registered by the stock firmware (12 bytes in flash): MITM off, Secure Connections off, I/O capability 3 = **NoInputNoOutput** (Just Works), wait for the peer's pairing request, bond on, passkey 0 | V (bytes), S (field layout of `gap_security_param_t`) |
| **Vendor service** `1f40eaf8-aab4-14a3-f1ba-f61f35cddbaa`: `1f400001` write (244) commands, `1f400002` notify, `1f400003` write (244) bulk data, `1f400004` notify. Carries the phone-app protocol: time and weather (op 04), image upload to the module's Bluetooth upload area at 0x5A4000, a temperature/status reply, an erase select (op 08) | V (decompile), V (PC app and tools use it on hardware) |
| **Freqchip OTA service** `0xFE00`: `FF03` read, `FF02` read+notify, `FF00` read (600), `FF01` write (600). It is the **unmodified SDK sample**. Commands (first byte): 0 type, 1 storage base, 2 version, **3 page erase**, 4 chip erase (does nothing), **5 write flash**, **6 read flash**, **7 write memory**, **8 read memory**, **9 reboot into a staged update** | V (decompile of the stock handler, matches the SDK sample S) |
| **No authentication anywhere in that service**: the handler checks no link encryption, no bond, no key, and the attributes carry no "authenticated" flag; a Just Works pairing would not stop anyone anyway because it is unauthenticated by design | V (decompile; read and memory write confirmed on hardware 2026-12-07) |
| **Reach, read:** all 16 MB of flash (opcode 6; done once by the owner: the 16 MB backup, verified identical to the ROM-boot-loader read), all RAM and the boot ROM (opcode 8). That includes the **bonding and key records at 0xFFD000 to 0xFFF000** | V |
| **Reach, write memory (opcode 7):** a copy to any address, RAM included. That is arbitrary code execution (overwrite a handler or a vector, then trigger it). Worked on hardware | V |
| **Reach, flash:** erase (opcode 3) is refused only below the end of the firmware image (stock: image size plus 0x2000), so it can erase everything above it: resource pack, GIF area, dial record, bond records. Write (opcode 5) checks only that consecutive writes follow each other; with the first-write state unset an address of 0 passes that check, which would reach the image header | V (decompile), I (the first-write case), **U** (erase and write were deliberately never exercised on a module) |
| **Reach, reboot (opcode 9):** builds a staged-update record from data previously written above the image and resets; the boot ROM then installs it over the firmware (the ROM's plain and delta update path is verified in our ROM analysis). So a radio-range attacker can **replace the whole firmware, persistently, with no key, no button and no pairing** | V (both halves of the chain), U (never run) |
| The module cannot be bricked beyond recovery by this: a broken image leaves the boot ROM in its boot loader, which the keyboard's UART reaches after a cable reconnect | V |
| What the hole does **not** reach: the keyboard. The module only ever acknowledges what the keyboard sends and has no frame that carries radio data to it. Code running on the module could however send any bytes on that UART, so the keyboard's parser of screen frames is the next surface | V (no such frame), I (parser exposure) |

**Who is exposed:** anyone with the stock firmware on the module and a phone or laptop in Bluetooth range, while the module advertises (it advertises whenever the screen is on, V). Our own firmware
replaces that image (below), so the hole closes by *not having that code*, not by patching it. The stock image stays in the owner's backup; flashing it back brings the hole back. We do not patch or redistribute the stock firmware.

## 2. What is in the ROM and what is in the closed library

The SDK's ROM symbol list (`syscall.txt`, 1,006 symbols, all with ROM addresses below 0x20000) and our ROM decompile agree:

| Layer | Where | Tag |
|---|---|---|
| Radio, link layer (advertising, scanning, connections, data length, 2M and coded PHY commands, encryption with LTK, extended advertising, periodic sync, ISO stubs), scheduler, HCI command handlers and event builders (about 170 `hci_*`/`llm_*`/`llc_*`/`lld_*` entries) | **ROM** | V |
| Kernel of that stack (`ke_*`: messages, tasks, timers, memory, events), `rwip_*` (init, scheduler `rwip_schedule`, sleep, ISRs `rwip_isr`/`rwble_isr`), AES-128 (`aes_*`, CMAC, k1 to k4, s1), **ECC P-256** (`ecc_*`: key generation, DH), `h4tl_*` HCI transport layer (H4 packets), `uart_*`, flash and QSPI helpers | **ROM** | V |
| Host: **GAP (`gapm_*`, `gapc_*`), GATT/ATT (`gattm_*`, `gattc_*`, `atts_*`, `attc_*`, `attm*`), L2CAP (`l2cc_*`, `l2cm_*`), SMP (`smpc_*`, 46 functions), the application-level `gap_*`/`gatt_*` API** | **only in the closed library `fr8000_stack.lib`**, linked into the stock image at 0x10003xxx to 0x1001xxxx. No `gap`, `att`, `l2c` or `smp` symbol exists in the ROM list or in the ROM decompile | V |
| Services (OTA, the vendor service, battery and so on) | **application code** (SDK samples, compiled into the image), not the library | V (stock functions `ota_*` are application functions next to ours-to-be), S |
| ROM start-up order: the ROM calls the image entry with stage 0, then does `system_init` and `intc_init`, entry stage 2, **`rwip_init`**, stages 3 and 4, then runs `rwip_schedule` forever. The stock image does not rely on that last part: its own `ble_stack_init` calls `rwip_init`, enables interrupt 0 (the radio), sends a first kernel message to the host task and loops `rwip_schedule` until the host answers | V |
| How the controller talks to a host in the ROM: **kernel messages** (event kinds 0x1101 command complete, 0x1102 command status, 0x1103 event, 0x1104 LE meta event, 0x1105 command, 0x1106 ACL data) sent with `ke_msg_send` to a host task whose id the ROM asks a callback for; or, when an external-host flag is set, **H4 packets** through `h4tl_write` and an "external interface" table of four functions (read, write, flow on, flow off) that `h4tl_init` is given. The ROM's own table for interface 0 is the UART one | V (ROM decompile), I (meaning of the id numbers, from the stack family's naming; the exact message layouts are U) |

So the answer to "host in ROM or library": **the controller and a raw HCI interface are in ROM; the host is only in the closed library.**

## 3. Can our firmware use the radio without the closed library?

Not today, and not without real work. Options, least to most effort:

| Option | What it needs | Open? | Tag |
|---|---|---|---|
| **A. No radio** (the situation now) | nothing | yes | V |
| **B. Link the closed library, register only our own service** | The library links with GNU tools (113 objects, all references resolve; `tools/screen_fw_gcc/`, an SDK example builds to 85 KB, V). We never compile the SDK's OTA or vendor sample code, so the hole code is absent. Needs: our start-up in the stock layout (RAM vector table, `ble_stack_configure` and `ble_stack_init`, interrupt 0 to `rwip_isr`/`rwble_isr`), a RAM and flash re-layout (our image is 143,624 of 155,648 bytes today and the library part is 85 KB or more; the flash area for firmware must grow beyond 0x26000, which the keyboard's restore tool does not allow yet), RAM for the stack (the stock image uses up to about 0x11008800; ours uses 0x11003000 to 0x11005400 and the stack to 0x11005C00), PMU and low-power clock set-up, a pairing and bond decision | **No: the library has no licence.** Fine for builds the owner makes from his own copy of the SDK; a binary containing it must not be published | V (links), I (all else), U (boots, RAM need, clocks) |
| **C. Our own minimal host on the ROM controller** | Write a small host: HCI commands (reset, event mask, set random address, advertising parameters and data, enable), LE connection and disconnection events, ACL data in and out, L2CAP fixed channels (ATT, signalling: answer connection-parameter requests; SMP: answer "pairing not supported"), an ATT server with MTU exchange, find information, find by type value, read by type, read by group type (so that Windows can discover the service), read, write request and command, notification, error responses; one static attribute table. About 800 to 1,200 lines of C, entirely ours. The controller side needs `rwip_init`, the radio interrupt and the kernel task glue | **Yes, fully open and publishable** | I |
| **D. Broadcast only** (no connection) | HCI scan commands and advertising-report events only; no ATT, no L2CAP, no SMP. The PC sends authenticated advertisements (Windows can publish manufacturer data advertisements, I). Enough for time and short toasts (about 15 bytes of payload per 31-byte packet after our counter and tag; longer with extended advertising, U); useless for themes and has no acknowledgement | Yes | I |

What is **not** derivable from our material and is therefore **U**: the exact kernel message layouts and task ids between the ROM controller and a host task (option C), whether the controller can be driven with the stack's own `hci_*` handlers from our code without the library's glue, how
the ROM expects the radio, 32 kHz clock and power to be set up (`pmu_sub_init` in the stock start-up does it; the registers are known in our analysis but not tested alone), where the random numbers come from, and the real radio performance (PHY, throughput).
**The first hardware step is therefore a controller-only test image** (section 8), which answers most of these.

**Least-bad path:** build B first as an opt-in, never-published build for the owner (fastest way to hardware truth about the radio, the clocks, RAM and the PC side), keep the protocol host-independent (it is: section 5), and replace B with C when the controller is understood. D is a cheap stop-gap for the time and toasts only.

## 4. Is the hole present while our firmware runs? What else could give wireless access?

| Finding | Tag |
|---|---|
| Our image does not contain the stock OTA or vendor service or any Bluetooth code. They are gone with the stock image (0x0 to 0x26000 rewritten) | V |
| Our `entry(stage)` never returns to the ROM (it copies its data and calls the application, which loops forever), so the ROM never reaches **stage 2, `rwip_init` or its scheduler**. The radio interrupt is never enabled (our vector table handles only UART0), the radio block is not initialised, no advertising can start | V (our source, ROM decompile) |
| Boot paths in the ROM that could start something wireless: the boot loader window (30 ms after power-up, only on UART0 PA0/PA1 from the keyboard cable: wired), the staged-update check (acts only if the record at 0x1000 to 0x1084 says so: nothing but the radio OTA writes it, and our image has no such record: bytes at 0x1084 are code), the "no valid image" path (boot loader again, wired). Nothing in the ROM starts the radio before the image does | V |
| Wake-up and timeouts: our firmware has no radio sleep or wake code; the ROM has no timer that restarts it | V (absence) |
| Other wireless blocks on the chip: only the BLE radio (RF block at 0x50024000 in our analysis). The 2.4 GHz receiver of the keyboard is on another chip | V |
| Physical routes (not wireless): SWD pins, the UART boot loader with the `MAGIC` read enable (no read protection, V), the keyboard's USB path. Out of scope here | V |
| **Residual risks with our firmware today:** none by radio. If the owner restores the stock image (recovery), the hole is back | V |

Check on hardware, once, after flashing our firmware: no advertiser at the module's address (a phone scanner such as nRF Connect, for example) and no current increase on the radio's supply (step 0 in section 8).

## 5. Security analysis and the protocol design

### 5.1 Threats

| Attacker | Wants | Notes |
|---|---|---|
| Passer-by in radio range, active | Write to the module: change the screen, flood notifications, erase themes, take over the firmware | The stock hole. Must be impossible without the key |
| Passive listener | Read toasts (message previews are private), time, theme data | Encrypt the application data, not only authenticate it |
| Replay of recorded frames | Re-send an old toast, an old theme write, old "delete theme" | Counters, bound to a fresh session |
| Man in the middle at first contact | Be the "PC" for the first pairing | Do not pair over the air in the first version; give the key over the wired path (USB through the keyboard), which an attacker in radio range cannot reach |
| Someone who occupies the single connection | Deny the PC | Cannot be prevented by crypto: idle timeout of 5 s for a connection that has not opened a session, disconnect after 3 bad frames; optionally the controller's filter accept list once the PC's address is known (spoofable: a speed bump only) |
| Malware on the PC | Same as the PC app | Out of scope; the key is as safe as the user's account (DPAPI) |
| Physical access (USB, cable, SWD) | Anything | Out of scope |

### 5.2 Decisions

1. **Security does not rely on Bluetooth pairing.** Just Works pairing is unauthenticated, Secure Connections with a passkey needs the library's SMP, and with option C we would have to write SMP ourselves.
   So the radio-level link stays unencrypted and unpaired (no "pairing" dialog in Windows: it only asks when an attribute requires encryption, I), and **everything meaningful is protected in the application layer**. With the closed-library build the attributes may additionally require authentication as defence in depth (S: `GATT_PROP_AUTHEN_WRITE`), but nothing depends on it.
2. **A per-device long-term key `K` (32 random bytes), provisioned over the wired path only.** The PC generates it (`wireless_proto.new_key`), sends it through the existing USB-to-keyboard-to-screen path in a new command that the radio path can never carry (the allowlist refuses it: section 5.4), and stores it (Windows: DPAPI via `ctypes`, stdlib; I). The screen stores it in its own flash sector. Provisioning again replaces the key and so un-pairs every older PC. A hardware gate on top (the user holds a key combination for the screen to show a "PAIR" prompt for 60 s) needs keyboard firmware changes and is optional.
   Physical presence (a cable) as the pairing step is the same trust the whole project already has for flashing; it needs no display code and no SMP.
3. **Session handshake against replay, no clock needed, no persistent counter needed:** on every connection the screen sends a device nonce `nd` (8 bytes); the PC answers with its nonce `nh` and a tag over both under `K`; both derive fresh session keys from `K`, `nd` and `nh`. A recorded session is useless in a new one because the keys differ, provided **`nd` never repeats for a key**. Without a hardware random number (U) the screen uses a boot counter kept in flash (append-only records in a 4 KB sector, 512 boots per erase) joined with a connection counter in RAM. The PC's nonce is `os.urandom`.
4. **Encrypt then MAC with HMAC-SHA-256 only** (counter-mode keystream, 8-byte tag). One primitive means one small piece of C and a stdlib-only PC reference. 64-bit tags are fine here because every wrong tag is an online guess, the device disconnects after 3 and each connection costs the attacker seconds; ChaCha20-Poly1305 would be faster but is not in the Python standard library, and the speed is not needed (section 6).
5. **One writable characteristic, one notify characteristic, same command frames as the keyboard link.** A message is `cmd` plus payload, exactly the bytes the UART protocol carries between `A5` and the checksum. The firmware calls the existing `handle_frame(cmd, payload, n)`; the upload commands 0x60 to 0x63 and their bounds in `flash_store` (only 0xB40000 to 0xFF0000 can ever be erased or written, V) are reused unchanged. The replies the firmware already builds for the UART go out as notifications through the same sealing.

### 5.3 Frames (also at the top of `wireless_proto.py` and `wireless_auth.h`; changing a byte changes both and the frozen test)

```
HELLO  device -> host  01 version nd(8)                      sent when the host enables notifications
OPEN   host -> device  02 nh(8) tag(8)                       tag = HMAC(K, "OZW1 open"   | nd | nh)[:8]
OPENED device -> host  03 tag(8)                             tag = HMAC(K, "OZW1 opened" | nd | nh)[:8]
DATA   either way      10 flags ctr(4) body tag(8)           flags: 1 first fragment, 2 last fragment
  k_mac = HMAC(K, "OZW1 mac" | nd | nh)      k_enc = HMAC(K, "OZW1 enc" | nd | nh)
  direction byte  'H' 0x48 host -> device, 'D' 0x44 device -> host
  keystream block i (32 bytes) = HMAC(k_enc, dir | ctr(4) | i);  body = plaintext XOR keystream
  tag = HMAC(k_mac, dir | type | flags | ctr | body)[:8]
```

Rules: counters start at 1 per direction per session and must strictly grow; a good tag with an old counter is a replay and is dropped; fragments of one message need consecutive counters; a message is at most 512 bytes (the screen's largest payload) and each frame at most 244 bytes (an ATT write at MTU 247; the stock firmware negotiates up to 251, V), so 230 bytes of message per frame; only one OPEN per connection; wrong length, type or tag counts as a bad frame, three bad frames end the connection; tags are compared in constant time (the C code does; the Python code uses `hmac.compare_digest`).

The device never needs a clock and stores nothing per session. The PC proves the key in OPEN, the device proves it in OPENED (so a rogue device cannot make the PC accept data from it).

### 5.4 What must never be exposed (enforced in firmware, mirrored in Python and tested against each other)

* No memory read, memory write, flash read, flash address from the radio, reboot, chip erase, staged-update or boot-loader command: none of them exists in our command set and the allowlist is a closed list (`ozw_cmd_allowed`, `wireless_proto.command_allowed`).
* Allowed from the radio: time 0x38, navigation 0x39, upload and queries 0x60 to 0x63 (bounded to the animation and theme areas by `flash_store`), values and strings 0x70 and 0x71, toast, timer, page set-up, spectrum, album art, brightness 0x72 to 0x77, cover 0x79 and the `0x78` sub-commands for the display mode (0 to 7, 0xFF), draw times (0xFE) and cover accept/ask/remove (0xF8 to 0xFA), the PC pages and notification reading 0x7A to 0x7C, the info query 0xFB.
* Refused: the keyboard's own frames (0x32 power, 0x35 status: the radio never speaks for the keyboard), the link-speed command 0x64, the clock and RAM self-tests (`0x78 00 F7`, `F6`, `FB`, `FC`, `FD`: they change the clock or write test patterns into RAM), the key-provisioning command (new, wired only), and everything unknown.
* No key material leaves the device. Notification bodies carry only what the UART replies carry today (status and numbers).

### 5.5 Not covered by this design (known gaps)

* Denial of service by occupying the connection or by jamming.
* Traffic analysis (frame sizes and timing show that a theme is being uploaded).
* Compromise of the PC's stored key, or of the key sector on the module (flash is readable over SWD and the boot loader; `MAGIC`, V).
* Forward secrecy: a stolen `K` decrypts recorded traffic. Acceptable here; a later key exchange (ECDH on the ROM's P-256 plus a number the user compares on the screen) would fix it and would also remove the cable from pairing. Not needed for version 1.

## 6. Limits and throughput (estimates; nothing measured)

| Quantity | Value | Tag |
|---|---|---|
| ATT payload per write at MTU 247 | 244 bytes; our overhead 14 bytes (type, flags, counter, tag) + 1 command byte, so 230 bytes of message | S, V (stock MTU up to 251) |
| Upload data per write (`0x61`: cmd, 00, offset(4), data) | 224 bytes (8-byte aligned offsets are required by the firmware, V) | design |
| Chunks for a 100 KB theme | 457 | calculation |
| Stop-and-wait (the current protocol: one chunk, one status reply) at a 7.5 ms, 15 ms, 30 ms connection interval | about 2 intervals per chunk: 7 s, 14 s, 27 s | I |
| With several writes per connection event (write without response, one reply per window of 8 chunks; needs a small firmware change in the upload state machine) | about 2 to 4 s | I, U (Windows radio behaviour, the module's flash speed) |
| Today over USB | about 4 KB/s: 36 s for 147 KB (V, measured), so about 25 s for 100 KB | V |
| Crypto cost on the module (HMAC-SHA-256, software, 48 MHz Cortex-M3) | about 8,000 compression calls for 100 KB (keystream plus tags): roughly 0.2 to 0.4 s in total | I |
| Flash erase and write time inside the theme area | not separated from the 36 s above | U |
| RAM for the C code | `ozw_t` 92 bytes (global), about 0.5 KB of stack at the deepest; the message buffer is the existing `up_buf` (448 bytes + 16, V). The notes say 0x11003000 to 0x11005400 is used and 0x11005400 up to 0x1100C000 is free: the 92 bytes belong there, not into the theme window's 60 spare bytes | V (size, by test), I (stack depth, headroom unmeasured), V (free RAM, from `screen-ram-clock.md`; untested with the radio) |

## 7. The PC side

| Finding | Tag |
|---|---|
| `bleak 3.1.0` and `winrt-runtime 4.2.1` (with `winrt-Windows.Devices.Bluetooth`) are **installed and import** in `D:/OpenZoom-research/qt-venv` (Python 3.15.2); the system Python imports `bleak` and `winrt` too; `cryptography` and PyNaCl are not installed (we do not need them). Nothing was installed or run against a device | V (import check) |
| The app already depends on `bleak>=0.22` (`requirements.txt`) and already talks to the **stock** vendor service with it (`ble.py`: find by name or service UUID, write with response, notify queue), so connection, notification and write code exists and is exercised on hardware | V |
| Windows needs no pairing for an unencrypted GATT service; bleak connects by address; reconnect by cached address, with a scan for the service UUID as the fallback. The module's address is its efuse MAC and stays the same | I |
| Windows 11 can request a throughput-optimised connection interval through the WinRT API; whether bleak 3.1.0 exposes it is not known, `winrt` can be called directly | I, U |
| Key store: the PC keeps `K` per module in the user's settings, protected with the Windows data-protection API through `ctypes` (no new package) | I |

**Transport interface.** The existing de facto interface is `oza.UsbLink`: `send(a5_frame)`, `wait(cmd, timeout, accept)`, `request(cmd, payload, timeout)`. Every PC function (uploads, brightness, cover, notifications, time, `_command`) already takes such a link object.
`wireless_proto.ScreenLink` writes that interface down as an abstract class, and `split_a5`/`join_a5` convert between the keyboard link's `A5` frames and the radio messages. A future `BleLink(ScreenLink)` therefore only has to: connect, enable notifications, run the handshake (`Host.on_hello`, `on_opened`), and turn `send(frame)` into `Session.seal(split_a5(frame))` writes and notifications into the `replies` queue. **No upload, theme or notification code changes.** `screenfeed.usb_sender()` is the one place that chooses the path; it would choose by availability and a setting (USB first, radio when no cable).
Two details to remember there: the upload chunk size is 448 for USB and `upload_chunk_size()` = 224 for the radio (`oza.CHUNK` would become a parameter), and the radio never carries `0x64` (link speed), which the app sends only to the keyboard path.

## 8. Implementation plan

Steps marked **HW** need the module (and the owner); the others can be done and tested without it.

| # | Step | Needs | Result to check |
|---|---|---|---|
| 0 | **Silence check.** With the current firmware: scan from a phone for an advertiser at the module's address; none expected. Also repeats once after any later firmware change | HW (owner, a phone) | Confirms section 4 (V by analysis only) |
| 1 | Done here: frame format, handshake, replay and fragment rules, allowlist, Python and C with tests (25 tests incl. RFC 4231, 70 combinations of key and data length against the C hash, the allowlist for all 256 commands) | PC | `pytest -q tests/test_wireless_proto.py` |
| 2 | Add the wired key-provisioning command and the key sector (blank sectors 0xFFB000 and 0xFFC000 in the backup are candidates: both blank V; 0xFFA000 is the dial record, 0xFFD000 to 0xFFF000 the old bond records) to `screen.c`; boot counter log; PC app: "pair" button that generates and sends `K`. Include `wireless_auth.h` only here. Host test for the flash bounds | PC for code and tests, HW to run it | Key survives a power cycle, readable only by comparing a tag (never sent back) |
| 3 | **Controller-only radio test.** Status 2026-12-17: the start-up could not be derived with enough confidence for a beacon, so a **read-only probe** was built first (`firmware/screen/ble_test/`, built, not run, section 8.1). It reads ROM variables, system and PMU registers and reports them; it enables nothing. The beacon image follows once the probe answers the U items there | HW (owner) | Probe report on screen and UART; then a scanner sees the beacon |
| 4 | **Connectable test image with a host.** Either option B (closed library, opt-in build, owner's own SDK copy, only our service registered) or option C (own host). Static service with the two characteristics, echo test: write 5 bytes, get them back as a notification | HW | `bleak` on Windows discovers the service and echoes (first end-to-end proof of the PC code against a radio) |
| 5 | Wire `wireless_auth.h` into the echo test: HELLO on subscribe, OPEN, OPENED, DATA both ways; 3-bad-frame disconnect; 5 s idle disconnect | HW | PC handshake works; a wrong key fails; a replayed capture fails |
| 6 | Hook DATA into `handle_frame` behind `ozw_cmd_allowed`; send the UART replies as notifications | HW | Time, toast and brightness work wirelessly |
| 7 | `BleLink(ScreenLink)` in the app with bleak; settings "use Bluetooth when no cable"; theme upload at 224 bytes per write; measure real throughput; then decide on windowing | PC code, HW to run | Upload of a theme over the air; timing recorded here |
| 8 | Security review of the result: scan the attribute table for anything writable or readable that is not ours; try forged frames from a second PC; confirm the stock services do not exist; check the build contains no OTA code (`strings`/symbol list) | HW | Written into this note |
| 9 | Replace option B by option C (own host) so the published firmware has no closed parts; decide whether to publish a wireless build | HW, large | |
| 10 | Optional: key exchange over the air with a number compared on the screen; keyboard key-combination gate; forward secrecy | later | |

### 8.1 Step 3: what the private sources establish about starting the ROM controller, and the probe image

Tags as above. Facts only, our wording; nothing from the SDK or the stock image is copied.

**Established (V from the ROM and stock disassembly unless marked):**

* The stock image is of type "application" (header image type 0x33333333): the ROM calls its entry only with stage 0, which does the whole start-up and never returns. The stock entry sets a list of ROM hook variables, points the vector table at RAM 0x11000000, runs the ROM `intc_init` and then its user start-up (PMU init, 48 MHz, RC clock calibration, stack configuration, `rwip_init`, main loop). Our entry works the same way, so our layout stays valid. V
* The ROM copies the 100-byte image header to **0x110000A0** (the ROM's "jump table", SDK `jump_table_t`) and reads its settings from there: entry +0x0C, **memory-init callback +0x10**, stack +0x14, local drift/wake-up times +0x1C to +0x22, **parameter get +0x24 and set +0x28** (callbacks the controller calls to read its Bluetooth address: id 1, 6 bytes, return 0 = success; the 6 bytes also sit in the header at +0x57), system option +0x2C, buffer sizes +0x3A to +0x42, `task_max` +0x4A, activity, connection and buffer counts +0x52 to +0x56. The stock header leaves the counts at 0 and its stack configuration function fills them in RAM. V (+S for the names)
* ROM `rwip_init(0)` does, in order: store the two parameter callbacks, `ke_init`, call the **memory-init callback**, call the **`rf_init` hook** (variable 0x110001B4) with the RF structure at 0x11000B54, `ecc_init`, `h4tl_init` (UART transport table, no read started unless system option bit 15), `hci_init`, call the **`rwble_hl_init` hook** (0x110001C0), `rwble_init` (link layer), AES, scheduler parts, `rwip_driver_init`, and last, unless option bit 8 (RTOS) is set, the **`appm_init` hook** (0x110001BC). Option bit 3 clear means no sleep code runs. V
* The ROM's initial values of all these hooks are **0**; calling the ROM without setting them is a jump to address 0. Hooks the ROM calls and the stock image sets: `rf_init`, `rwble_hl_init`, `appm_init`, `gapc_get_conidx` (0x110001B8, connection handle to index; only for connection events), **`ke_task_handler_get_user` (0x110001DC; the ROM's message-handler lookup tail-calls it with (message id, task id, handler found) and returns its result, so it must return its third argument)**, `sch_arb_event_start_direct` (0x110001E4; the stock value is the ROM function 0x1B1D5), and sleep-only hooks. V
* Memory: the callback hands the ROM heaps with `ke_mem_init(type, base, size)` (type 3 is enough: `ke_malloc` falls back to any initialised heap, and resets the chip with code 0xF2F2F2F2 if none can serve); the stock callback gives type 3 all RAM between its configuration arrays and 0x1100C000. The stack configuration carves, from a RAM start address, arrays of 16 B per activity, 4 B per advertising activity, 8 B per receive and per transmit buffer, 8 B per advertising activity again and 0x3C B per activity, then calls the ROM `em_ble_generate_base_address_table`, `ble_util_buf_init_env` and `llm_init_act_info_buf`, and clears the exchange memory 0x40004000 (8 KB). V (sizes), U (a minimal set of numbers that works)
* Interrupts: the whole controller uses **interrupt 0** (BLE core); the ROM `rwble_isr` (0x1A6C1) is a complete handler, the stock image uses its own RAM copy with extra patches. Enable: NVIC 0 set-enable, plus bit 30 of the BLE core control word 0x40000000, after the stock sets system bits (reg 0x04 bit 15, reg 0x0C bit 21). Scheduling: call `rwip_schedule` in a loop. V
* **Command path:** the ROM function `hci_cmd_received(opcode, length, parameters, 0)` is what the H4 transport calls for a complete command; it unpacks into a kernel message (id 0x1105) for the link-layer manager task (task 0), whose handlers are the `hci_*_cmd_handler` functions. Results come back through `hci_send_2_host`: command complete 0x1101 / status 0x1102 / event 0x1103 / LE meta 0x1104 as kernel messages to the host task (task id 7 for non-connection commands, from the command table) unless the "external host" flag (0x11000151) is set, when they go out as H4 bytes through the ROM UART table (that would put binary on our keyboard link). A kernel task of type 7 created with `ke_task_create` and a handler table (entries 8 bytes: id, pointer) is the clean way to receive them. V (decompile), I (task numbering from the code paths, not tested)
* **Advertising commands** (opcode group 0x20): set advertising parameters (0x2006: min/max interval, type, own and peer address type, peer address, channel map 0x07, filter policy; the handler needs interval >= 0x20 and the type ADV_NONCONN_IND = 3), set advertising data (0x2008: length byte and 31 bytes), enable (0x200A). Advertising names and flags are plain AD structures, our own. The device address is the 6 bytes returned for parameter id 1 by the callback in the header (public address). V (handlers), I (that these alone start a legacy non-connectable advertiser)
* The **radio itself**: the ROM's own RF set-up (`rf_init_rom`: RF function table, BLE-core interface registers 0x40000070 to 0x4000009C) exists, but the stock image's hook additionally writes a table of **84 words into the RF block at 0x50024000** and sets system register 0x04 bits 23 to 26. Whether the radio transmits without that table is **U**; the table is hardware configuration from the vendor image and is not placed in this repository. V (that the stock does it), U (necessity)
* Not done by the ROM and so ours to do: PMU initialisation (stock `pmu_sub_init`; the registers and values were not extracted yet), low-power RC clock calibration (only needed for sleep, I), random seed. U

**Why no beacon yet.** Three items would be guesses: (1) the PMU and radio-supply set-up that the stock does before the radio is used, (2) the RF register table, which we may not copy into the repository and whose necessity is unknown, (3) a working small set of buffer and heap numbers for the ROM allocators (a wrong value ends in `platform_reset`, harmless but uninformative). A beacon built on guesses would answer nothing if silent. So the first image is a probe.

**The probe `firmware/screen/ble_test/ble_test.bin`** (4,040 bytes of image, padded to 0x26000; SHA-256 497092ed...6ec82; `sh build.sh`, `-Os -Wall -Wextra -Werror`): header as `psram_test` (30 ms boot window, stack 0x11005C00), no watchdog (nothing it does can stall: it reads only RAM, ROM and the system and PMU registers our other images already read), RAM stage marker at 0x1100DFF8 (`BLEP`), shown if a previous run was cut short. It **writes no register of any peripheral** (apart from the display, UART and PMU-access block it needs to report) and never touches the BLE core, the RF block or the exchange memory. It reports: S1 the ROM's copy of our header (checkword must read 0x51525251) and the hook variables 0x11000148 to 0x1100027B (expect zeros except the ROM defaults I derived: feature mask 0x0001F9FF, slot function 0x0001AC25, stdout pointers); S2 system registers 0x50000000 to 0x5000003C (the clock-enable bits the BLE block needs, so that the beacon image can tell whether they are already set); S3 PMU registers 0x00 to 0x7F; S4 eight ROM words. Screen: title, header check, option and image-type words, system registers, PMU read count, checksums; UART: the full dump (lines `JT`, `HK`, `SY`, `PM`, `ROM`) after about 2 s.

**What the probe answers (the U items):** whether the ROM data copy of our header is as expected; the state of the clock gates and PMU registers our image inherits from the ROM, which the beacon image has to extend; the ROM defaults. **Next (step 3b):** from the report, write the PMU part and decide the RF-table question (an image variant that reads the table from the owner's private dump at build time, never committed). Then the beacon (`rwip_init` with our callbacks, kernel task 7, the three commands, `rwip_schedule` loop) with watchdog and stage reporting as in `psram_test`.

Decisions for the owner: (a) accept the cable-provisioned key as the pairing model for version 1 (recommended); (b) option B as a never-published build first, or go straight to the larger option C; (c) the firmware area must grow beyond 0x26000 for option B, which means a change in the keyboard's restore tool and the `--force` flows; (d) radio duty cycle versus battery, since the screen is powered from the keyboard (not measured).

## 9. Risks

| Risk | Note |
|---|---|
| The ROM controller cannot be driven without the library's glue | Step 3 answers it before any host work |
| The radio needs clock or PMU set-up our firmware does not do (48 MHz CPU, our own interrupt table) | The stock firmware runs the radio at its own settings; step 3 starts from the stock values |
| RAM and flash do not fit the library build | Image is 143,624 of 155,648 bytes now; area must grow; RAM re-layout |
| Closed library has no licence | Opt-in personal builds only; option C for anything published |
| Radio and display both busy: the screen draws with the CPU, the stack has timing deadlines | The stock firmware does both; our upload and draw loops poll the keyboard link and would need the same for the radio |
| A bug in our host (option C) is a new remote attack surface | The application protocol authenticates every byte before it reaches any handler; the attribute table is static and small; fuzz the host on the PC before use |
| Nonce reuse after a failed flash write of the boot counter | The counter sector is checked and a failed write keeps the radio off |
| Windows quirks (caching of the GATT table, connection interval) | Use a stable service layout, version byte in HELLO |

## 10. What was built and how it was tested

| File | What | Level |
|---|---|---|
| `pc-app/openzoom_app/wireless_proto.py` | Frame format, handshake (`Host`, `Device` reference model), `Session` (seal, receive, fragments, counters), allowlist, A5 helpers, `ScreenLink` interface, upload chunk size. Stdlib only (`hmac`, `hashlib`, `os`, `struct`) | designed, unit-tested on the PC; radio unverified |
| `firmware/screen/app/wireless_auth.h` | The device side in C: SHA-256, HMAC (any key length), handshake, tag check, replay and fragment rules, keystream, allowlist. No libc, no heap; `ozw_t` 92 bytes. **Not included by `screen.c`** | designed, unit-tested on the PC (host build); not built for the Cortex-M3, radio unverified |
| `firmware/screen/app/test/ozw_host.c` | RFC 4231 test vectors (cases 1 to 4, 6, 7) and a line interpreter that lets the Python tests drive the C code | host test |
| `pc-app/tests/test_wireless_proto.py` | 25 tests: RFC 4231, key separation, frozen frames, round trips, 512-byte messages in fragments, every flipped bit refused, replay, reorder, reflection, other session, wrong key, open replayed on a new connection, fragment rules, allowlist, A5 helpers, a 100 KB theme in 457 writes, and the same frames through the C code (HMAC on 70 key/data length pairs, handshake, 8 message sizes, C-made frames opened by Python and byte-identical, refusal codes and bad counters identical, allowlist for all 256 commands and 14 sub-values) | `QT_QPA_PLATFORM=offscreen D:/OpenZoom-research/qt-venv/Scripts/python.exe -m pytest -q tests/test_wireless_proto.py -p no:cacheprovider` (needs the host C compiler found by `_gcc()`, else the C tests are skipped) |

Result on 2026-12-17: 25 passed. Not done: any Cortex-M3 build or size measure (no ARM compiler on this machine), any use of the radio, any change to `screen.c`, the app UI or the keyboard firmware.
