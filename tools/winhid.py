# SPDX-License-Identifier: GPL-3.0-or-later
"""Minimal Windows HID access via ctypes (no third-party packages).

Commands (keyboard VID 5542 / PID C987 by default):
  winhid.py list
  winhid.py listen <interface-number> <seconds>      read-only: print input reports
  winhid.py info                                     send the stock 0xFB info query on the
                                                     Raw-HID interface (MI_01) and print replies
  winhid.py screen [last]                            OpenZoom: screen link counters (or last frame)
  winhid.py trace                                    OpenZoom: reset log (how the last runs ended)
  winhid.py flog                                     OpenZoom: screen link events while the screen was off
  winhid.py screen rom [addr] [len] [--compare F] [--out F]
                                                     OpenZoom test: read one block of the screen module's
                                                     flash through its ROM boot loader (read only; arm,
                                                     then reconnect the screen cable within 2 minutes)
  winhid.py screen rombackup <start> <end> --out F [--compare F]
                                                     OpenZoom test: read flash start..end through the ROM
                                                     boot loader in one session (read only)
  winhid.py screen romwrite [--unprotect]            OpenZoom test: through the boot loader, check that block
                                                     0x70000 (4 KB) is blank, erase it, write 512 bytes, read
                                                     back, erase again (firmware ZD_SCREEN_ROM=yes only);
                                                     --unprotect: lift the flash write protection for the
                                                     test (volatile) and put it back afterwards
  winhid.py screen romstatus                         OpenZoom test: read the screen flash's ID and status
                                                     register through the boot loader (read only)
  winhid.py screen romrestore --image BACKUP.bin     OpenZoom test (restore build only): rewrite the screen
                                                     module's firmware area 0x0-0x26000 from a backup image,
                                                     block 0 last, each block read back and compared
  winhid.py screen romverify --compare BACKUP.bin [start end] [--chunk N]
                                                     OpenZoom test: the module hashes its flash (MD5, 1 MB
                                                     pieces, default 64 KB) and the PC compares with the backup (read only)
  winhid.py screen romclear                          OpenZoom test: after a STUCK result, with the screen
                                                     cable out: let the keyboard talk to the screen again
  winhid.py screen rompin <PA4|PA11|PC15> [ms]       OpenZoom test: arm the read test, pull one screen
                                                     control pin low for ms (default 200), and see whether
                                                     the module restarts into its boot loader
The info query is the same packet zoom-sync sends on connect
(framing documented by zoom-sync, MIT).
"""
import ctypes as C, ctypes.wintypes as W, sys, time, threading, uuid

VID, PID = 0x5542, 0xC987
IDS = ((0x5542, 0xC987), (0x1209, 0xCA75))  # stock ID, and the pid.codes ID requested for later
setupapi = C.WinDLL('setupapi', use_last_error=True)
hidd = C.WinDLL('hid', use_last_error=True)
k32 = C.WinDLL('kernel32', use_last_error=True)
k32.CreateFileW.restype = W.HANDLE
setupapi.SetupDiGetClassDevsW.restype = W.HANDLE

class GUID(C.Structure):
    _fields_ = [('d1', W.DWORD), ('d2', W.WORD), ('d3', W.WORD), ('d4', C.c_ubyte * 8)]
class SP_DEVICE_INTERFACE_DATA(C.Structure):
    _fields_ = [('cbSize', W.DWORD), ('guid', GUID), ('flags', W.DWORD), ('res', C.c_void_p)]
class HIDP_CAPS(C.Structure):
    _fields_ = [('Usage', W.USHORT), ('UsagePage', W.USHORT), ('InLen', W.USHORT),
                ('OutLen', W.USHORT), ('FeatLen', W.USHORT), ('res', W.USHORT * 17),
                ('rest', W.USHORT * 10)]

def devices():
    g = GUID(); hidd.HidD_GetHidGuid(C.byref(g))
    h = setupapi.SetupDiGetClassDevsW(C.byref(g), None, None, 0x12)
    i = 0; out = []
    while True:
        d = SP_DEVICE_INTERFACE_DATA(); d.cbSize = C.sizeof(d)
        if not setupapi.SetupDiEnumDeviceInterfaces(W.HANDLE(h), None, C.byref(g), i, C.byref(d)): break
        i += 1
        need = W.DWORD()
        setupapi.SetupDiGetDeviceInterfaceDetailW(W.HANDLE(h), C.byref(d), None, 0, C.byref(need), None)
        buf = C.create_string_buffer(need.value)
        C.cast(buf, C.POINTER(W.DWORD))[0] = 8  # cbSize for x64
        if setupapi.SetupDiGetDeviceInterfaceDetailW(W.HANDLE(h), C.byref(d), buf, need, None, None):
            path = C.wstring_at(C.addressof(buf) + 4)
            if any(("vid_%04x&pid_%04x" % i) in path.lower() for i in IDS): out.append(path)
    setupapi.SetupDiDestroyDeviceInfoList(W.HANDLE(h))
    return out

def open_dev(path):
    h = k32.CreateFileW(path, 0xC0000000, 3, None, 3, 0, None)
    if h in (None, W.HANDLE(-1).value):
        h = k32.CreateFileW(path, 0x80000000, 3, None, 3, 0, None)
    if h in (None, W.HANDLE(-1).value): return None, None
    pp = C.c_void_p(); caps = HIDP_CAPS()
    hidd.HidD_GetPreparsedData(W.HANDLE(h), C.byref(pp))
    hidd.HidP_GetCaps(pp, C.byref(caps)); hidd.HidD_FreePreparsedData(pp)
    return h, caps

def find(mi):
    for p in devices():
        if ('&mi_%02x' % mi) in p.lower() and '&col' not in p.lower():
            return p
    for p in devices():
        if ('&mi_%02x' % mi) in p.lower(): return p

def reader(h, n, sink, stop):
    while not stop.is_set():
        buf = C.create_string_buffer(n); got = W.DWORD()
        if k32.ReadFile(W.HANDLE(h), buf, n, C.byref(got), None) and got.value:
            sink(buf.raw[:got.value])
        else:
            break

def run_reader(h, n, seconds, sink):
    stop = threading.Event(); t = threading.Thread(target=reader, args=(h, n, sink, stop), daemon=True)
    t.start(); time.sleep(seconds); stop.set(); k32.CancelIoEx(W.HANDLE(h), None); t.join(1)

def crc16(data):
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else crc << 1
            crc &= 0xFFFF
    return crc

def packet(cmd, payload, sub=0x02):
    p = bytearray(32); p[8] = 0xA5; p[9] = cmd; p[11] = len(payload)
    p[12:12 + len(payload)] = payload
    p[12 + len(payload)] = (sum(p[9:]) & 0xFF) ^ 0xFF
    p[0] = 0x1C; p[1] = sub; p[5] = 4 + len(payload) + 1
    c = crc16(p); p[6] = c & 0xFF; p[7] = c >> 8
    return bytes([0]) + bytes(p)

if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'list'
    if cmd == 'list':
        for p in devices():
            h, caps = open_dev(p)
            print(p, '' if not h else 'UP=%04X U=%04X in=%d out=%d feat=%d' % (caps.UsagePage, caps.Usage, caps.InLen, caps.OutLen, caps.FeatLen))
            if h: k32.CloseHandle(W.HANDLE(h))
    elif cmd == 'listen':
        mi, secs = int(sys.argv[2]), float(sys.argv[3])
        h, caps = open_dev(find(mi))
        print('listening MI_%02d in=%d for %.0fs' % (mi, caps.InLen, secs), flush=True)
        def sink(b):
            txt = b[1:].rstrip(b'\0')
            print(repr(txt.decode('latin-1')) if all(32 <= x < 127 or x in (9, 10, 13) for x in txt) else b.hex(' '), flush=True)
        run_reader(h, caps.InLen, secs, sink)
    elif cmd == 'screen' and len(sys.argv) > 2 and sys.argv[2] in ('rom', 'rombackup', 'rompin', 'romwrite', 'romclear', 'romstatus', 'romrestore', 'romverify'):  # OpenZoom: ROM boot-loader read test
        import queue
        args = sys.argv[3:]
        opt = {}
        for name in ('--compare', '--out', '--image', '--chunk'):
            if name in args:
                i = args.index(name); opt[name] = args[i + 1]; del args[i:i + 2]
        unprotect = '--unprotect' in args
        if unprotect: args.remove('--unprotect')
        force = '--force' in args
        if force: args.remove('--force')
        backup = sys.argv[2] == 'rombackup'
        writetest = sys.argv[2] == 'romwrite'
        statusq = sys.argv[2] == 'romstatus'
        restore = sys.argv[2] == 'romrestore'
        verify = sys.argv[2] == 'romverify'
        FW_END = 0x26000
        pin = None
        if sys.argv[2] == 'rompin':
            PINS = {'PA4': 1, 'PA11': 2, 'PC15': 4}
            if not args or args[0].upper() not in PINS: sys.exit('usage: screen rompin <PA4|PA11|PC15> [ms]')
            pin = PINS[args[0].upper()]; pulse_ms = int(args[1], 0) if len(args) > 1 else 200
            if not 1 <= pulse_ms <= 2000: sys.exit('ms must be 1..2000')
            addr, length = 0, 128
        elif restore:
            if '--image' not in opt: sys.exit('usage: screen romrestore --image BACKUP.bin')
            addr, length = 0, 256
        elif statusq or verify:
            if verify and '--compare' not in opt: sys.exit('usage: screen romverify --compare BACKUP.bin [start end]')
            addr, length = 0, 16
        elif writetest:
            addr, length = 0x70000, 256  # first read: start of the test block (must be blank)
        elif backup:
            if len(args) < 2 or '--out' not in opt: sys.exit('usage: screen rombackup <start> <end> --out FILE [--compare FILE]')
            addr, end = int(args[0], 0), int(args[1], 0)
            if end <= addr or addr % 256 or end % 256: sys.exit('start and end must be multiples of 256, end > start')
            length = 256
        else:
            addr = int(args[0], 0) if args else 0
            length = int(args[1], 0) if len(args) > 1 else 128
            if not 1 <= length <= 256: sys.exit('length must be 1..256')
        h, caps = open_dev(find(1)); wh, _ = open_dev(find(1))
        q = queue.Queue(); stop = threading.Event()
        t = threading.Thread(target=reader, args=(h, caps.InLen, q.put, stop), daemon=True); t.start()
        def ask(sub, extra=b''):
            pkt = bytes([0, 0x2C, sub]) + extra
            pkt += bytes(33 - len(pkt))
            while not q.empty(): q.get_nowait()
            k32.WriteFile(W.HANDLE(wh), pkt, len(pkt), C.byref(W.DWORD()), None)
            end = time.time() + 1.0
            while time.time() < end:
                try: r = q.get(timeout=0.2)
                except queue.Empty: continue
                if r[1] == 0x2C and r[2] == sub: return r
            sys.exit('no reply from the keyboard (firmware without the boot-loader test?)')
        STEPS = ['idle', 'armed: reconnect the screen cable now', 'waiting for ok', 'read enable sent',
                 'read sent', 'session open', 'leaving the boot loader', 'done', 'failed',
                 'erase sent', 'write sent',
                 'STUCK: the module may still be in its boot loader; the keyboard stays silent. Disconnect the screen cable, '
                 'then run "winhid.py screen romclear" and reconnect it', 'query sent', 'status write sent', 'hashing on the module']
        ERRS = ['none', 'no greeting within 2 minutes', 'no "ok" after our answer (too late?)',
                'read enable refused or no reply', 'read refused, wrong echo or no reply',
                'no reply to leave', 'cancelled', 'could not send on the UART',
                'erase or write refused or no reply']
        def fetch(n):
            data = b''
            while len(data) < n:
                c = ask(2, len(data).to_bytes(2, 'little'))
                if c[5] == 0: break
                data += bytes(c[6:6 + c[5]])
            return data
        if sys.argv[2] == 'romclear':  # after a STUCK end, once the screen cable was out
            r = ask(1)
            if r[3] != 11: sys.exit('nothing to clear (step: %s)' % (STEPS[r[3]] if r[3] < len(STEPS) else r[3]))
            ask(3); r = ask(1)
            sys.exit('cleared; the keyboard talks to the screen again (step: %s). Reconnect the screen cable.' % STEPS[r[3]])
        r = ask(0, addr.to_bytes(4, 'little') + length.to_bytes(2, 'little') + bytes([1 if backup or writetest or statusq or restore or verify else 0]) + (b'\x5a\xa5' if restore else b''))
        if r[3] != 1: sys.exit('keyboard says a test is already running; wait or unplug to reset')
        if pin:
            if ask(6, bytes([pin]) + pulse_ms.to_bytes(2, 'little'))[3] != 1:
                ask(3); sys.exit('keyboard refused the pulse')
            print('armed; pin %s pulled low for %d ms' % (args[0].upper(), pulse_ms), flush=True)
            pin_deadline = time.time() + pulse_ms / 1000 + 3
        else:
            print('armed: read %d bytes at flash 0x%X. Reconnect the screen module cable now (2 minutes).' % (length, addr), flush=True)
        last = None
        try:
            while True:
                r = ask(1); step, err = r[3], r[4] & 0x3F
                if step != last:
                    print('step:', STEPS[step] if step < len(STEPS) else step, flush=True); last = step
                if step >= 7 or ((backup or writetest or statusq or restore or verify) and step == 5): break
                if pin and step == 1 and time.time() > pin_deadline:
                    ask(3)
                    print('NO restart: no greeting within 3 s after the pulse (pin %s, %d ms)' % (args[0].upper(), pulse_ms))
                    stop.set(); k32.CancelIoEx(W.HANDLE(h), None); t.join(1); sys.exit(0)
                time.sleep(0.05 if pin else 0.3)
        except KeyboardInterrupt:
            ask(3); sys.exit('cancelled')
        if verify and step == 5:
            import hashlib
            ref = open(opt['--compare'], 'rb').read()
            vstart = int(args[0], 0) if args else 0
            vend = int(args[1], 0) if len(args) > 1 else len(ref)
            if not 0 <= vstart < vend <= min(len(ref), 0x1000000): ask(5); sys.exit('range outside the backup file or the 16 MB flash')
            CH = int(opt.get('--chunk', '0x10000'), 0)
            if not 1 <= CH <= 0x100000: ask(5); sys.exit('--chunk must be 1..0x100000')
            bad = []; t0 = time.time()
            try:
                for a in range(vstart, vend, CH):
                    n = min(CH, vend - a)
                    if ask(12, a.to_bytes(4, 'little') + n.to_bytes(4, 'little'))[3] != 1: ask(5); sys.exit('keyboard refused the MD5 request at 0x%X' % a)
                    end = time.time() + 12
                    while time.time() < end:
                        r = ask(1)
                        if r[3] != 14: break
                        time.sleep(0.05)
                    if r[3] != 5 or not r[4] & 0x80: sys.exit('MD5 at 0x%X: session ended: step %s, error %d' % (a, STEPS[r[3]] if r[3] < len(STEPS) else r[3], r[4] & 0x3F))
                    got = fetch(16); want = hashlib.md5(ref[a:a + n]).digest()
                    same = got == want
                    if not same: bad.append(a)
                    print('0x%06X-0x%06X: %s (%.1f s)' % (a, a + n, 'same' if same else 'DIFFERS (module %s, backup %s)' % (got.hex(), want.hex()), time.time() - t0), flush=True)
            except KeyboardInterrupt:
                ask(5); sys.exit('cancelled, left the boot loader')
            ask(5); time.sleep(0.5); r = ask(1)
            print('left the boot loader:', STEPS[r[3]] if r[3] < len(STEPS) else r[3])
            print('VERIFY: 0x%X-0x%X %s' % (vstart, vend, 'IDENTICAL to the backup' if not bad else 'DIFFERS in %d piece(s) starting at %s' % (len(bad), ', '.join('0x%X' % b for b in bad))))
            stop.set(); k32.CancelIoEx(W.HANDLE(h), None); t.join(1)
            sys.exit(0)
        if statusq and step == 5:
            res = {}
            for cmdq, name in ((0x23, 'id'), (0x1B, 'status')):
                if ask(10, bytes([cmdq]))[3] != 1: ask(5); sys.exit('keyboard refused the query')
                end = time.time() + 3
                while time.time() < end:
                    r = ask(1)
                    if r[3] != 12: break
                    time.sleep(0.01)
                if r[3] != 5: sys.exit('query 0x%02X: session ended: step %d error %d' % (cmdq, r[3], r[4] & 0x3F))
                res[name] = bytes(r[26:33])
            ask(5); time.sleep(0.5); r = ask(1)
            i, st = res['id'], res['status']
            print('flash ID reply  :', i.hex(' '), '-> JEDEC id bytes', i[1:4].hex(' ') if i[0] == 0x24 else '(unexpected reply)')
            sr1, sr2 = st[5], st[6]
            print('status reply    :', st.hex(' '), '-> SR1 0x%02X, SR2 0x%02X' % (sr1, sr2) if st[0] == 0x1C else '(unexpected reply)')
            if st[0] == 0x1C:
                print('  common SPI NOR meaning (depends on the chip): WIP=%d WEL=%d BP0-2=%d%d%d BP3/TB=%d BP4/SEC=%d SRP0=%d | SR2: SRP1=%d QE=%d CMP=%d'
                      % (sr1 & 1, sr1 >> 1 & 1, sr1 >> 2 & 1, sr1 >> 3 & 1, sr1 >> 4 & 1, sr1 >> 5 & 1, sr1 >> 6 & 1, sr1 >> 7, sr2 & 1, sr2 >> 1 & 1, sr2 >> 6 & 1))
                print('  block protect bits set: %s' % ('YES' if sr1 & 0x7C else 'no'))
            print('left the boot loader:', STEPS[r[3]] if r[3] < len(STEPS) else r[3])
            stop.set(); k32.CancelIoEx(W.HANDLE(h), None); t.join(1)
            sys.exit(0)
        if (writetest or restore) and step == 5:
            BLOCK = 0x70000
            state = {'modified': False}
            def bail(msg):
                if restore and state['modified']:  # never start a possibly half-written firmware: stay in the boot loader
                    stop.set(); k32.CancelIoEx(W.HANDLE(h), None)
                    sys.exit(msg + '\nThe module stays in its boot loader and the keyboard stays silent. Run the same '
                             'restore again: disconnect the screen cable, start the command, reconnect the cable.')
                ask(5); stop.set(); k32.CancelIoEx(W.HANDLE(h), None)
                sys.exit(msg)
            def wait_open(busy_step, what):
                end = time.time() + 3
                while time.time() < end:
                    r = ask(1)
                    if r[3] != busy_step: break
                    time.sleep(0.01)
                if r[3] != 5:
                    bail('%s: session ended: %s (error %d, last reply byte 0x%02X)' % (what, STEPS[r[3]] if r[3] < len(STEPS) else r[3], r[4] & 0x3F, r[11]))
                return r
            def read(a):
                if ask(4, a.to_bytes(4, 'little') + (256).to_bytes(2, 'little'))[3] != 1: bail('read refused at 0x%X' % a)
                r = wait_open(4, 'read 0x%X' % a)
                if not r[4] & 0x80: bail('read failed at 0x%X' % a)
                return fetch(256)
            def read_block(at=BLOCK):
                return b''.join(read(at + i) for i in range(0, 0x1000, 256))
            def erase(at=BLOCK):
                if ask(7, at.to_bytes(4, 'little'))[3] != 1: bail('keyboard refused the erase at 0x%X' % at)
                wait_open(9, 'erase')
            def write(a, data):
                for o in range(0, len(data), 26):
                    c = data[o:o + 26]
                    if ask(8, o.to_bytes(2, 'little') + bytes([len(c)]) + c)[3] != 1: bail('staging refused')
                if ask(9, a.to_bytes(4, 'little') + len(data).to_bytes(2, 'little'))[3] != 1: bail('keyboard refused the write')
                wait_open(10, 'write 0x%X' % a)
            def query_sr():
                if ask(10, bytes([0x1B]))[3] != 1: bail('keyboard refused the status query')
                end = time.time() + 3
                while time.time() < end:
                    r = ask(1)
                    if r[3] != 12: break
                    time.sleep(0.01)
                if r[3] != 5 or r[26] != 0x1C: bail('status query failed: step %d error %d' % (r[3], r[4] & 0x3F))
                return r[31], r[32]
            def set_sr(on):
                if ask(11, bytes([1 if on else 0]))[3] != 1: bail('keyboard refused the status write')
                wait_open(13, 'status write')
            if restore:
                img = open(opt['--image'], 'rb').read()[:FW_END]
                if len(img) != FW_END: bail('image file too short')
                if not r[4] & 0x40: bail('the keyboard firmware is not a restore build (ZD_SCREEN_ROM_RESTORE=yes)')
                t0 = time.time()
                cur = b''.join(read_block(a) for a in range(0, FW_END, 0x1000))
                diff = sum(x != y for x, y in zip(cur, img))
                print('1. read the firmware area (%.0f s): %s' % (time.time() - t0, 'identical to the image' if not diff else '%d bytes differ from the image' % diff), flush=True)
                if diff and not force: bail('the module differs from the image: nothing written, left the boot loader (use --force to write it anyway)')
                sr1, sr2 = query_sr(); print('2. status: SR1 0x%02X SR2 0x%02X' % (sr1, sr2), flush=True)
                if sr2 != 0x02: bail('SR2 is not 0x02; nothing written')
                set_sr(False)
                sr1, sr2 = query_sr(); print('   protection off (volatile): SR1 0x%02X SR2 0x%02X' % (sr1, sr2), flush=True)
                if sr1 & 0x7C or sr2 != 0x02: set_sr(True); bail('the flash did not take the volatile status write; nothing written')
                order = list(range(0x1000, FW_END, 0x1000)) + [0]  # block 0 (image header) last
                state['modified'] = True
                t0 = time.time()
                for n, a in enumerate(order):
                    want = img[a:a + 0x1000]
                    for attempt in (1, 2):
                        erase(a)
                        for p_ in range(0, 0x1000, 256):
                            page = want[p_:p_ + 256]
                            if page != b'\xff' * 256: write(a + p_, page)
                        got = read_block(a)
                        if got == want: break
                        print('   block 0x%05X: read-back differs (%d bytes), attempt %d' % (a, sum(x != y for x, y in zip(got, want)), attempt), flush=True)
                    else:
                        bail('block 0x%05X could not be written correctly' % a)
                    if n % 8 == 7 or a == 0:
                        print('3. rewritten %d of %d blocks (%.0f s), last 0x%05X' % (n + 1, len(order), time.time() - t0, a), flush=True)
                set_sr(True)
                sr1, sr2 = query_sr(); print('4. protection back on: SR1 0x%02X SR2 0x%02X' % (sr1, sr2), flush=True)
                ask(5); time.sleep(0.5); r = ask(1)
                print('5. left the boot loader:', STEPS[r[3]] if r[3] < len(STEPS) else r[3])
                print('RESTORE DONE: all %d blocks rewritten and read back identical to the image' % len(order))
                stop.set(); k32.CancelIoEx(W.HANDLE(h), None); t.join(1)
                sys.exit(0)
            unprotected = False
            try:
                if unprotect:
                    sr1, sr2 = query_sr(); print('0. status before: SR1 0x%02X SR2 0x%02X' % (sr1, sr2), flush=True)
                    if sr2 != 0x02: ask(5); sys.exit('SR2 is not 0x02 as expected; nothing changed, left the boot loader')
                    set_sr(False); unprotected = True
                    sr1, sr2 = query_sr(); print('0. protection off (volatile): SR1 0x%02X SR2 0x%02X' % (sr1, sr2), flush=True)
                    if sr1 & 0x7C or sr2 != 0x02:
                        set_sr(True); ask(5); sys.exit('the flash did not take the volatile status write; protection put back, nothing written')
                before = read_block()
                if before != b'\xff' * 0x1000:
                    ask(5); sys.exit('block 0x%X is not blank (%d bytes not FF): nothing written, left the boot loader' % (BLOCK, sum(x != 0xFF for x in before)))
                print('1. block 0x%X is blank' % BLOCK, flush=True)
                erase(); print('2. erased', flush=True)
                pattern = bytes((i * 7 + 0x5A) & 0xFF for i in range(512))
                write(BLOCK, pattern[:256]); write(BLOCK + 256, pattern[256:]); print('3. wrote 512 bytes', flush=True)
                got = read_block()
                ok1 = got[:512] == pattern and got[512:] == b'\xff' * (0x1000 - 512)
                print('4. read back:', 'MATCHES the pattern, rest blank' if ok1 else 'DIFFERS (%d bytes)' % sum(a != b for a, b in zip(got, pattern + b'\xff' * (0x1000 - 512))), flush=True)
                erase()
                after = read_block()
                ok2 = after == b'\xff' * 0x1000
                print('5. erased again:', 'block blank again' if ok2 else 'NOT blank (%d bytes not FF)' % sum(x != 0xFF for x in after), flush=True)
                if unprotected:
                    set_sr(True); unprotected = False
                    sr1, sr2 = query_sr(); print('6. protection back on: SR1 0x%02X SR2 0x%02X' % (sr1, sr2), flush=True)
            except KeyboardInterrupt:
                ask(3); sys.exit('cancelled')
            ask(5); time.sleep(0.5); r = ask(1)
            print('left the boot loader:', STEPS[r[3]] if r[3] < len(STEPS) else r[3])
            print('WRITE TEST PASSED' if ok1 and ok2 else 'WRITE TEST FAILED')
            stop.set(); k32.CancelIoEx(W.HANDLE(h), None); t.join(1)
            sys.exit(0)
        if backup and step == 5:
            out = bytearray(); a = addr; t0 = time.time()
            try:
                while True:
                    if not r[4] & 0x80: sys.exit('read at 0x%X failed' % a)
                    block = fetch(256)
                    if len(block) != 256: ask(5); sys.exit('short block at 0x%X' % a)
                    out += block; a += 256
                    if a >= end: break
                    if (a - addr) % 0x4000 == 0:
                        print('  0x%X  (%.0f s)' % (a, time.time() - t0), flush=True)
                    if ask(4, a.to_bytes(4, 'little') + (256).to_bytes(2, 'little'))[3] != 1:
                        sys.exit('keyboard refused the read at 0x%X' % a)
                    while True:
                        r = ask(1); step = r[3]
                        if step != 4: break
                    if step != 5:
                        sys.exit('session ended at 0x%X: step %s, error %d' % (a, STEPS[step] if step < len(STEPS) else step, r[4] & 0x3F))
            except KeyboardInterrupt:
                ask(3); sys.exit('cancelled')
            ask(5)
            time.sleep(0.5); r = ask(1)
            print('read %d bytes in %.0f s; leave: %s' % (len(out), time.time() - t0, STEPS[r[3]] if r[3] < len(STEPS) else r[3]))
            open(opt['--out'], 'wb').write(out); print('saved', opt['--out'])
            import hashlib; print('sha256', hashlib.sha256(out).hexdigest())
            if '--compare' in opt:
                with open(opt['--compare'], 'rb') as f:
                    f.seek(addr); ref = f.read(len(out))
                bad = [i for i in range(len(out)) if i >= len(ref) or ref[i] != out[i]]
                print('MATCHES the backup' if not bad else 'DIFFERS from the backup: %d bytes, first at 0x%X' % (len(bad), addr + bad[0]))
            stop.set(); k32.CancelIoEx(W.HANDLE(h), None); t.join(1)
            sys.exit(0)
        rx = r[12] | r[13] << 8; greet_s = r[14] | r[15] << 8
        print('result: %s; error: %s; data ok: %s; last reply byte 0x%02X; bytes from the ROM: %d; greeting after %d s'
              % (STEPS[step], ERRS[err] if err < len(ERRS) else err, bool(r[4] & 0x80), r[11], rx, greet_s))
        print('last bytes while waiting for text:', bytes(r[16:24]).hex(' '), bytes(r[16:24]))
        if pin:
            g = r[24] | r[25] << 8
            print('RESTART: greeting %s ms after the start of the pulse' % ('none' if g == 0xFFFF else g))
        if r[4] & 0x80:
            data = fetch(length)
            for i in range(0, len(data), 16):
                print('%08X  %s' % (addr + i, data[i:i + 16].hex(' ')))
            if '--out' in opt:
                open(opt['--out'], 'wb').write(data); print('saved', opt['--out'])
            if '--compare' in opt:
                with open(opt['--compare'], 'rb') as f:
                    f.seek(addr); ref = f.read(len(data))
                print('MATCHES the backup' if ref == data else 'DIFFERS from the backup (%d of %d bytes differ)'
                      % (sum(x != y for x, y in zip(ref, data)) + abs(len(ref) - len(data)), len(data)))
        stop.set(); k32.CancelIoEx(W.HANDLE(h), None); t.join(1)
    elif cmd == 'screen':  # OpenZoom diagnostic: screen link state
        h, caps = open_dev(find(1)); wh, _ = open_dev(find(1))
        replies = []; stop = threading.Event()
        t = threading.Thread(target=reader, args=(h, caps.InLen, replies.append, stop), daemon=True); t.start()
        sub = sys.argv[2] if len(sys.argv) > 2 else ''
        pkt = bytes([0, 0x1F if sub == 'boot' else 0x1E if sub else 0x1D]) + bytes(31)
        k32.WriteFile(W.HANDLE(wh), pkt, len(pkt), C.byref(W.DWORD()), None)
        time.sleep(1.0); stop.set(); k32.CancelIoEx(W.HANDLE(h), None); t.join(1)
        for r in replies:
            if r[1] == 0x1F:  # `screen boot`: first raw bytes after start; b'freqchip' = the screen's ROM boot handshake
                raw = bytes(r[6:6 + r[2]]); ms = r[3] | r[4] << 8
                print('boot capture: %d bytes, first after %s ms, pins=%d: %s %r' % (r[2], 'none' if ms == 0xFFFF else ms, r[5], raw.hex(' '), raw))
                print('ROM handshake seen' if b'freqchip' in raw else 'no ROM handshake in the captured bytes')
            if r[1] == 0x1E:
                print('last frame:', bytes(r[3:3 + r[2]]).hex(' '))
            if r[1] == 0x1D:
                print('PB4 high=%d PB6 high=%d swapped=%d rx_bytes=%d frames=%d late_wakes=%d stuck_shift_fixes=%d state=%d combo=%d reset=%02x good_combos=%02x good_swaps=%d edges(PB4,PB6)=%d,%d swapped:%d,%d fn_del_presses=%d last_kb_key=%d off_calls=%d blank=%d vbus_edges=%d uptime_s=%d' % (r[2], r[3], r[4], r[5] | r[6] << 8, r[7] | r[8] << 8, r[9], r[10], r[11], r[12], r[13], r[14], r[15], r[16], r[17], r[18], r[19], r[20], r[21], r[22], r[23], r[24], r[25] | r[26] << 8))
    elif cmd == 'trace':  # OpenZoom: reset log that survives resets
        h, caps = open_dev(find(1)); wh, _ = open_dev(find(1))
        data = bytearray()
        for off in range(0, 210, 30):
            replies = []; stop = threading.Event()
            t = threading.Thread(target=reader, args=(h, caps.InLen, replies.append, stop), daemon=True); t.start()
            pkt = bytes([0, 0x20, off]) + bytes(30)
            k32.WriteFile(W.HANDLE(wh), pkt, len(pkt), C.byref(W.DWORD()), None)
            time.sleep(0.5); stop.set(); k32.CancelIoEx(W.HANDLE(h), None); t.join(1)
            r = [x for x in replies if x[1] == 0x20 and x[2] == off]
            data += bytes(r[0][3:33]) if r else bytes(30)
        import struct
        magic, boots, dropped, msl, mwk, soff, skeep, blanks, sreq, lps, sku, sks, bctx = struct.unpack_from('<IBBBBBBBBHBBB', data, 0)
        lmax = struct.unpack_from('<H', data, 18)[0]; srej = data[17]
        print('magic=%08x boots=%d dropped_keys=%d mcu_sleeps=%d mcu_wakes=%d screen_off_cmds=%d keepalive_pulses=%d blanks=%d sleep_requests=%d loops_per_s=%d loop_max_us=%d scan_glitches_rejected=%d off_skipped_usb=%d off_skipped_state=%d blank_ctx=%02x(b0 vbus,b1 chg,b2 wl,b3 susp,b4 active,b5 FnCaps,b6 scr_on)' % (magic, boots, dropped, msl, mwk, soff, skeep, blanks, sreq, lps, lmax, srej, sku, sks, bctx))
        names = {0: '?', 1: 'DFU_FALLBACK', 2: 'SHUTDOWN', 3: 'FAULT', 4: 'FAULT2'}
        for i in range(6):
            f, mark, st, batt, up, wakes, stage, pc, low, lows, tx, rx, ms, wl = struct.unpack_from('<BBBBHBBIHHHHHH', data, 20 + i * 24)
            flags = [n for b, n in ((2, 'PIN'), (3, 'POR'), (4, 'SW'), (5, 'WDT'), (6, 'WWDT'), (7, 'LP')) if f >> b & 1]
            stages = {0: '-', 1: 'pre_init', 2: 'post_init', 3: 'led_power', 4: 'screen_init', 5: 'radio_init', 6: 'running'}
            print('run -%d: start=%-10s end=%-12s stage=%-11s ms=%5d up=%5ds vbus=%d wl=%d shift=%d scr_on=%d asleep=%d usb_susp=%d low<2.9V=%d (last %s s) scr_tx=%d scr_rx=%d batt=%d%% wakes=%d wake_link_ms=%d pc=%08x' % (i, '+'.join(flags) or hex(f), names.get(mark, mark), stages.get(stage, stage), ms, up, st & 1, st >> 1 & 1, st >> 2 & 1, st >> 3 & 1, st >> 4 & 1, st >> 5 & 1, low, 'never' if lows == 0xFFFF else lows, tx, rx, batt, wakes, wl, pc))
        sm = struct.unpack_from('<8H', data, 164)  # longest single call per task since power-up (us), see zd_trace.h ZD_STALL_*
        sl_ms, sl_tk, mpt, es, tf = struct.unpack_from('<IIHBB', data, 180)  # deep-sleep clock, zd_trace.h
        print('sleep_clock: last_slept_ms=%d last_slept_ticks=%d ms_per_tick=%s ertc_state=%d(b0 started,b1 advancing,b2 calibrated,b3 kept over reset,b4 sleep unmeasured: clock stale) time_fixes=%d' % (sl_ms, sl_tk, ('%.1f' % (mpt / 10)) if mpt else 'uncalibrated', es, tf))
        kl, ks, ky = struct.unpack_from('<BBH', data, 192)  # saved screen clock, zd_trace.h
        print('saved_clock: load=%d(b0 ran,b1 magic ok,b2 check ok,b3 time restored from flash,b4 time rebuilt from ERTC) saves_since_start=%d year_in_flash=%d' % (kl, ks, ky))
        print('stall_max_us: rgb_flush=%d zw_task=%d radio_task=%d screen_task=%d sleep_task=%d flash_write=%d housekeeping=%d (loop_max_us above = longest whole pass in the last second)' % sm[:7])
    elif cmd == 'flog':  # OpenZoom: screen link events (kept over resets)
        h, caps = open_dev(find(1)); wh, _ = open_dev(find(1))
        import struct
        data = bytearray(300)
        for off in list(range(0, 255, 30)) + [255]:  # the offset is one byte, so the tail is cut
            replies = []; stop = threading.Event()
            t = threading.Thread(target=reader, args=(h, caps.InLen, replies.append, stop), daemon=True); t.start()
            k32.WriteFile(W.HANDLE(wh), bytes([0, 0x21, off]) + bytes(30), 33, C.byref(W.DWORD()), None)
            time.sleep(0.4); stop.set(); k32.CancelIoEx(W.HANDLE(h), None); t.join(1)
            r = [x for x in replies if x[1] == 0x21 and x[2] == off]
            if r: data[off:off + 30] = bytes(r[0][3:33])
        magic, head = struct.unpack_from('<IB', data, 0)
        print('magic=%08x head=%d' % (magic, head))
        ents = [struct.unpack_from('<IBBB5s', data, 8 + i * 12) for i in range(24)]
        names = {0: 'FROM screen', 1: 'TO screen', 2: 'BOOT', 3: 'stray byte'}
        for i in range(24):  # oldest first
            ms, d, c, ln, b = ents[(head + i) % 24]
            if ms == 0 and d == 0 and c == 0: continue
            print('%8d ms  %-11s cmd=%02x len=%d  %s' % (ms, names.get(d, d), c, ln, b[:min(ln, 5)].hex(' ')))
    elif cmd == 'pcs':  # OpenZoom: PC samples before the last watchdog reset
        h, caps = open_dev(find(1)); wh, _ = open_dev(find(1))
        replies = []; stop = threading.Event()
        t = threading.Thread(target=reader, args=(h, caps.InLen, replies.append, stop), daemon=True); t.start()
        k32.WriteFile(W.HANDLE(wh), bytes([0, 0x22]) + bytes(31), 33, C.byref(W.DWORD()), None)
        time.sleep(0.5); stop.set(); k32.CancelIoEx(W.HANDLE(h), None); t.join(1)
        import struct
        r = [x for x in replies if x[1] == 0x22]
        if r:
            v = struct.unpack_from('<7I', bytes(r[0][2:30]))
            print('head', v[6])
            for i in range(6): print('pc[%d] = %08x' % (i, v[(v[6] + i) % 6]))
    elif cmd == 'pcx':  # OpenZoom: UART/NVIC state sampled at the last watchdog hang
        h, caps = open_dev(find(1)); wh, _ = open_dev(find(1))
        replies = []; stop = threading.Event()
        t = threading.Thread(target=reader, args=(h, caps.InLen, replies.append, stop), daemon=True); t.start()
        k32.WriteFile(W.HANDLE(wh), bytes([0, 0x23]) + bytes(31), 33, C.byref(W.DWORD()), None)
        time.sleep(0.5); stop.set(); k32.CancelIoEx(W.HANDLE(h), None); t.join(1)
        import struct
        r = [x for x in replies if x[1] == 0x23]
        if r:
            v = struct.unpack_from('<7I', bytes(r[0][2:30]))
            for n, x in zip(['UART5 STS', 'USART2 STS', 'UART5 CTRL1|CTRL3<<16', 'USART2 CTRL1|CTRL3<<16', 'IABR0', 'IABR1', 'IABR2'], v): print('%-24s %08x' % (n, x))
    elif cmd == 'rlog':  # OpenZoom: radio AT command log
        h, caps = open_dev(find(1)); wh, _ = open_dev(find(1))
        import struct
        size = 8 + 120 * 16
        data = bytearray(size + 30)
        for off in range(0, size, 29):
            replies = []; stop = threading.Event()
            t = threading.Thread(target=reader, args=(h, caps.InLen, replies.append, stop), daemon=True); t.start()
            k32.WriteFile(W.HANDLE(wh), bytes([0, 0x24, off & 255, off >> 8]) + bytes(29), 33, C.byref(W.DWORD()), None)
            time.sleep(0.25); stop.set(); k32.CancelIoEx(W.HANDLE(h), None); t.join(1)
            r = [x for x in replies if x[1] == 0x24 and x[2] == (off & 255) and x[3] == off >> 8]
            if r: data[off:off + 29] = bytes(r[0][4:33])
        magic, head = struct.unpack_from('<IB', data, 0)
        print('magic=%08x head=%d' % (magic, head))
        for i in range(120):
            ms, d, tx = struct.unpack_from('<IB11s', data, 8 + ((head + i) % 120) * 16)
            if ms == 0 and d == 0 and not tx.strip(bytes([0])): continue
            print('%8d ms  %-5s %s' % (ms, 'TO' if d == 0 else 'FROM', tx.split(bytes([0]))[0].decode('latin1')))
    elif cmd == 'info':
        h, caps = open_dev(find(1))
        print('Raw HID in=%d out=%d' % (caps.InLen, caps.OutLen))
        replies = []
        wh, _ = open_dev(find(1))  # separate handle: a pending read blocks writes on the same one
        stop = threading.Event()
        t = threading.Thread(target=reader, args=(h, caps.InLen, replies.append, stop), daemon=True); t.start()
        pkt = packet(0xFB, bytes([0x00]))
        print('send', pkt.hex(' '))
        ok = k32.WriteFile(W.HANDLE(wh), pkt, len(pkt), C.byref(W.DWORD()), None)
        print('write ok' if ok else 'write failed %d' % C.get_last_error())
        time.sleep(1.0); stop.set(); k32.CancelIoEx(W.HANDLE(h), None); t.join(1)
        for r in replies: print('recv', r.hex(' '))
