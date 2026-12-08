"""BLE transport + upload flow (bleak). Reply semantics mirror tools/zoom_ble_upload.py.

Only the image-upload sequence is implemented. No OTA/reset/factory commands.
"""
import asyncio
import threading

from . import protocol as P


class UploadError(Exception):
    """Base class; message is user-facing."""


class DeviceNotFound(UploadError):
    pass


class DeviceBusy(UploadError):
    pass


class Cancelled(UploadError):
    pass


# One Bluetooth job at a time (upload or clock sync): the screen accepts a single connection.
BLE_LOCK = threading.Lock()


def sync_time(dt, address=None):
    """Set the screen clock over the screen's own Bluetooth link. Blocking; run it on a worker thread.
    Raises UploadError subclasses (message is user-facing)."""
    if not BLE_LOCK.acquire(blocking=False):
        raise DeviceBusy("Another Bluetooth job is running.")
    try:
        async def go():
            from bleak import BleakClient
            addr = await find_device(address)
            try:
                cm = BleakClient(addr, timeout=20)
                await cm.__aenter__()
            except Exception as e:
                raise DeviceNotFound("Could not connect to the screen: %s. Close the phone app and retry." % e)
            try:
                link = _Link(cm)
                await link.start()
                r = await link.cmd(P.time_cmd(dt), lambda r: len(r) >= 8 and r[0] == 0x88, timeout=4)
                if r is None:
                    raise UploadError("The screen did not answer the time command.")
            finally:
                try:
                    await cm.__aexit__(None, None, None)
                except Exception:
                    pass
        asyncio.run(go())
    finally:
        BLE_LOCK.release()


class _Link:
    def __init__(self, client):
        self.c = client
        self.q = asyncio.Queue()

    def _on_notify(self, _, data):
        self.q.put_nowait(bytes(data))

    async def start(self):
        await self.c.start_notify(P.NOTIFY_CHAR, self._on_notify)

    def drain(self):
        while not self.q.empty():
            self.q.get_nowait()

    async def cmd(self, pkt, want, timeout=8.0):
        self.drain()
        await self.c.write_gatt_char(P.CMD_CHAR, pkt, response=True)
        return await self.wait(want, timeout)

    async def wait(self, want, timeout):
        loop = asyncio.get_running_loop()
        end = loop.time() + timeout
        while True:
            left = end - loop.time()
            if left <= 0:
                return None
            try:
                r = await asyncio.wait_for(self.q.get(), left)
            except asyncio.TimeoutError:
                return None
            if want(r):
                return r


async def find_device(address=None, timeout=8):
    from bleak import BleakScanner
    if address:
        return address
    found = await BleakScanner.discover(timeout=timeout, return_adv=True)
    for _, (dev, adv) in found.items():
        if P.SERVICE in (adv.service_uuids or []) or (dev.name or "") == P.NAME:
            return dev.address
    raise DeviceNotFound("Screen not found. Is the keyboard on, in range, and the phone app closed?")


class Uploader:
    """Runs one upload; call cancel() from any thread."""

    def __init__(self, log=print, progress=None):
        self.log = log
        self.progress = progress or (lambda f: None)
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    def _check(self):
        if self._cancel.is_set():
            raise Cancelled("Cancelled by user.")

    async def _status(self, link):
        r = await link.cmd(P.STATUS_CMD, P.is_status_reply)
        return None if r is None else r[13]

    async def scan(self, address=None):
        addr = await find_device(address)
        self.log(f"Found screen: {addr}")
        return addr

    async def upload(self, blob: bytes, address=None):
        """Raises UploadError subclasses on failure; returns None on success."""
        if not BLE_LOCK.acquire(blocking=False):
            raise DeviceBusy("Another Bluetooth job (clock sync) is running. Retry in a moment.")
        try:
            return await self._upload(blob, address)
        finally:
            BLE_LOCK.release()

    async def _upload(self, blob: bytes, address=None):
        from bleak import BleakClient
        blocks = P.build_writes(blob)
        self.log(f"{len(blob)} bytes, {len(blocks)} blocks")
        self._check()
        self.log("Scanning...")
        addr = await find_device(address)
        self._check()
        try:
            client_cm = BleakClient(addr, timeout=20)
            await client_cm.__aenter__()
        except Exception as e:
            raise DeviceNotFound(f"Could not connect to {addr}: {e}. Close the phone app and retry.")
        try:
            link = _Link(client_cm)
            await link.start()
            self.log(f"Connected {addr}")
            self.log(f"Status byte: {await self._status(link)}")
            self._check()
            r = await link.cmd(P.dial_start_cmd(len(blob)), P.is_dial_reply)
            if r is None:
                raise UploadError("No reply from the screen to the start command.")
            if r[10] in (1, 5):
                raise DeviceBusy("The screen refused the upload (busy or invalid). Wait a moment and retry.")
            self._check()
            r = await link.cmd(P.ERASE_CMD, P.is_erase_reply, timeout=30)
            if r is None or r[10] != 2:
                raise UploadError("Erase was not confirmed by the screen; upload aborted.")
            for _ in range(100):
                self._check()
                if await self._status(link) == 3:
                    break
                await asyncio.sleep(0.1)
            else:
                raise UploadError("The screen never became ready; upload aborted.")
            self.log("Writing...")
            link.drain()
            for i, wr in enumerate(blocks):
                for pkt in wr:
                    self._check()
                    await client_cm.write_gatt_char(P.DATA_CHAR, pkt, response=False)
                    await asyncio.sleep(0.03)
                ack = await link.wait(P.is_block_ack, 10)
                self.progress((i + 1) / len(blocks))
                if ack is None:
                    self.log(f"Block {i + 1}/{len(blocks)}: no ack")
                elif ack[10] in (1, 6):
                    raise UploadError(f"Screen reported error {ack[10]} on block {i + 1}; stopped.")
                await asyncio.sleep(0.04)
            self.log("Done.")
        finally:
            try:
                await client_cm.__aexit__(None, None, None)
            except Exception:
                pass
