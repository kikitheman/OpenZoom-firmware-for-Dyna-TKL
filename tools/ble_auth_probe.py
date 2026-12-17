"""Probe for the authenticated Bluetooth link to the screen module (image ble_auth_*, docs/screen-bluetooth.md 8.11 and 8.14).

    python tools/ble_auth_probe.py --key-file <32-byte key file> [options]
    python tools/ble_auth_probe.py --scan            (only looks for the device, no connection, no key needed)

Connects, opens the authenticated session, asks the device for its chunk size and buffer, prints the connection parameters the device sees
(interval, latency, timeout, ATT MTU, data length, PHY), measures round trips and the throughput of a --blob of acknowledged messages.
With the speed image (ble_auth_fast*) the options below ask the DEVICE to change the link, one after the other, and measure again after each:

    --window N        messages in flight at once (default 4; 1 = wait for every acknowledgement)
    --blob BYTES      size of the throughput test (default 16384)
    --piece BYTES     bytes per message (default 200, at most 226 for big chunks)
    --mtu N           use at most N-3 bytes per write (default 247: whatever the link allows); 23 = the old 20-byte chunks
    --interval-ms X   ask the central (Windows) for a connection interval of about X ms (L2CAP update request; Windows may refuse)
    --dle             ask for long link-layer packets (HCI LE Set Data Length 251 bytes)
    --phy2m           ask for the 2 Mbit/s PHY (may drop the link if the radio set-up does not support it)
    --sweep           the same as --interval-ms 7.5 --dle and a measurement after each (not --phy2m)

Prints only non-secret results: the 16-bit key id, timings, counts. The key is read from the file and never printed.
Needs bleak (the Qt app's virtual environment has it)."""
import argparse
import asyncio
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pc-app"))
from openzoom_app import ble_link as B  # noqa: E402


async def scan(name, seconds):
    from bleak import BleakScanner
    try:
        found = await BleakScanner.discover(timeout=seconds, return_adv=True)
    except Exception as e:  # no adapter, Bluetooth off, no permission
        print("Bluetooth scan failed:", type(e).__name__, e)
        return 2
    print("%d devices seen" % len(found))
    hit = False
    for d, adv in found.values():
        if (adv.local_name or d.name) == name:
            hit = True
            print("found %r, signal %d dBm, address %s" % (name, adv.rssi, d.address))
    if not hit:
        print("%r not seen" % name)
    return 0 if hit else 1


def show_stats(label, st):
    print("  %s: interval %.2f ms, latency %d, timeout %d ms, ATT MTU %d, data length tx %d rx %d octets (time %d/%d us), PHY tx %d rx %d "
          "(1 = 1M, 2 = 2M), L2CAP update answer %s (sent %d), device stack used %d bytes" %
          (label, st["interval_ms"], st["latency"], st["timeout_ms"], st["att_mtu"], st["dle_tx"], st["dle_rx"], st["dle_time_tx"],
           st["dle_time_rx"], st["phy_tx"], st["phy_rx"], "none" if st["l2cap_result"] == 255 else str(st["l2cap_result"]),
           st["l2cap_sent"], st["stack_used"]))


async def probe(a):
    if a.key_file:
        key = B.load_key(a.key_file)
    else:  # the key this PC paired with (tools/ble_pair.py)
        from openzoom_app import ble_provision as P
        key = P.KeyStore().load_active()
        if key is None:
            print("not paired yet: run tools/ble_pair.py, or give --key-file")
            return 2
    print("key id", B.key_id(key), "(compare with 'KEY xxxx' on the screen)")
    t = B.BleakTransport(a.name, a.address)
    link = B.BleLink(t, key, chunk_delay=a.chunk_delay, chunk_cap=a.mtu - 3)
    t0 = time.perf_counter()
    await link.connect()
    print("connected and authenticated in %.2f s (stack MTU %s, largest write %d)" % (time.perf_counter() - t0, t.mtu, t.max_chunk))
    results = []
    try:
        v = await link.negotiate()
        print("device:", v, "-> chunk %d bytes, message bytes per frame %d" % (link.chunk, link.max_body))
        try:
            show_stats("link", await link.stats())
        except Exception as e:
            print("  (no stats: this image has no speed options: %s)" % type(e).__name__)
        lat = []
        for _ in range(a.pings):
            t1 = time.perf_counter()
            await link.ping(b"")
            lat.append((time.perf_counter() - t1) * 1000)
        print("ping round trip ms: min %.0f  median %.0f  max %.0f  (%d pings)" % (min(lat), statistics.median(lat), max(lat), len(lat)))
        print("set_time status:", await link.set_time())
        print("toast status:", await link.toast("OPENZOOM BLE OK", 5))

        async def measure(label, window):
            secs = await link.blob(a.blob, a.piece, window)
            rate = a.blob / secs
            results.append((label, link.window_used, rate))
            print("  %-26s window %d: %d bytes in %.2f s = %.0f bytes/s" % (label, link.window_used, a.blob, secs, rate))

        if a.blob:
            print("throughput (messages of %d bytes, each acknowledged):" % a.piece)
            await measure("start", 1)
            if a.window > 1:
                await measure("start", a.window)
        steps = []
        if a.sweep or a.interval_ms:
            steps.append(("interval %.1f ms" % (a.interval_ms or 7.5), lambda: link.conn_params(a.interval_ms or 7.5, (a.interval_ms or 7.5) * 2, 0, 4000)))
        if a.sweep or a.dle:
            steps.append(("data length 251", lambda: link.data_len(251, 2120)))
        if a.phy2m:
            steps.append(("PHY 2M", lambda: link.phy(2)))
        for label, fn in steps:
            print("asking for %s ..." % label)
            print("  device status:", await fn())
            await asyncio.sleep(2.5)
            show_stats("after", await link.stats())
            if a.blob:
                await measure(label, a.window)
        try:
            st = await link.stats()
            print("device: crypto per frame avg %d us, max %d us; receive buffer peak %d bytes, drops %d" %
                  (st["crypto_avg_us"], st["crypto_max_us"], st["fifo_peak"], st["fifo_drops"]))
        except Exception:
            pass
        if link.errors:
            print("link errors seen:", link.errors[:5])
        if results:
            print("summary: " + "; ".join("%s w%d %.0f B/s" % r for r in results))
    finally:
        await link.close()
    print("done; read the screen (INT, MTU, DLE, PHY, CPU, FIFO, STK rows) and report them")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--key-file", default=os.environ.get("OZ_BLE_KEY_FILE"))
    ap.add_argument("--name", default=B.DEFAULT_NAME)
    ap.add_argument("--address")
    ap.add_argument("--blob", type=int, default=16384)
    ap.add_argument("--piece", type=int, default=200)
    ap.add_argument("--window", type=int, default=4)
    ap.add_argument("--mtu", type=int, default=247)
    ap.add_argument("--interval-ms", type=float)
    ap.add_argument("--dle", action="store_true")
    ap.add_argument("--phy2m", action="store_true")
    ap.add_argument("--sweep", action="store_true")
    ap.add_argument("--pings", type=int, default=20)
    ap.add_argument("--chunk-delay", type=float, default=0.0, help="seconds between chunks (raise it if the screen shows CH BAD counts)")
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--scan-seconds", type=float, default=6.0)
    a = ap.parse_args()
    if a.scan:
        return asyncio.run(scan(a.name, a.scan_seconds))
    try:
        return asyncio.run(probe(a))
    except Exception as e:
        print("failed:", type(e).__name__, e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
