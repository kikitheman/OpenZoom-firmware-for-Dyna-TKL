"""Read-only: query a Windows USB hub port for connection speed and descriptors.
usage: usbdesc.py <hub instance id> <port>"""
import ctypes as C, ctypes.wintypes as W, sys, struct
k = C.WinDLL('kernel32', use_last_error=True)
k.CreateFileW.restype = W.HANDLE
hub = sys.argv[1].replace(chr(92), '#'); port = int(sys.argv[2])
path = chr(92)*2 + '.' + chr(92) + hub + '#{f18a0e88-c30c-11d0-8815-00a0c906bed8}'
h = k.CreateFileW(path, 0x40000000, 2, None, 3, 0, None)
if h in (None, W.HANDLE(-1).value): sys.exit('open hub failed %d' % C.get_last_error())
def ioctl(code, inbuf, outlen):
    out = C.create_string_buffer(outlen); n = W.DWORD()
    ok = k.DeviceIoControl(W.HANDLE(h), code, inbuf, len(inbuf), out, outlen, C.byref(n), None)
    if not ok: raise OSError(C.get_last_error())
    return out.raw[:n.value]
# IOCTL_USB_GET_NODE_CONNECTION_INFORMATION_EX = 0x220448
r = ioctl(0x220448, struct.pack('<I', port) + b'\0' * 400, 512)
dd = r[4:22]; speed = r[23]
print('speed code:', speed, {0: 'Low', 1: 'Full', 2: 'High', 3: 'Super'}.get(speed))
bl, bt, bcdUSB, cls, sub, proto, mps0, vid, pid, bcdDev, iM, iP, iS, ncfg = struct.unpack('<BBHBBBBHHHBBBB', dd)
print('bcdUSB=%04X class=%02X mps0=%d VID=%04X PID=%04X bcdDevice=%04X configs=%d' % (bcdUSB, cls, mps0, vid, pid, bcdDev, ncfg))
# IOCTL_USB_GET_NODE_CONNECTION_INFORMATION_EX_V2 = 0x22045C (protocols / speed flags)
try:
    v2 = ioctl(0x22045C, struct.pack('<IIII', port, 16, 7, 0), 16)
    print('V2 supported=%X flags=%X' % struct.unpack_from('<II', v2, 8))
except OSError as e: print('V2 n/a', e)
# IOCTL_USB_GET_DESCRIPTOR_FROM_NODE_CONNECTION = 0x220410 : config descriptor
req = struct.pack('<IBBHHH', port, 0x80, 6, 0x0200, 0, 1024)
cfg = ioctl(0x220410, req + b'\0' * 1024, 12 + 1024)[12:]
i = 0
while i < len(cfg) and cfg[i]:
    L, T = cfg[i], cfg[i+1]; b = cfg[i:i+L]
    if T == 2: print('CONFIG total=%d ifaces=%d attr=%02X maxpower=%dmA' % (struct.unpack_from('<H', b, 2)[0], b[4], b[7], b[8]*2))
    elif T == 4: print(' IF %d alt %d eps=%d class=%02X sub=%02X proto=%02X' % (b[2], b[3], b[4], b[5], b[6], b[7]))
    elif T == 5: print('   EP %02X attr=%02X mps=%d interval=%d' % (b[2], b[3], struct.unpack_from('<H', b, 4)[0], b[6]))
    elif T == 0x21: print('   HID bcd=%04X reportlen=%d' % (struct.unpack_from('<H', b, 2)[0], struct.unpack_from('<H', b, 7)[0]))
    i += L
