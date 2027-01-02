"""Start-up work: pages built on first use, keyboard reads off the UI thread, thread-safe transport."""
import threading
import time



def test_transport_serialises_requests():
    """Two threads asking at once must not interleave one request with the other's answer."""
    from openzoom_app import hid_win
    calls, order = [], []

    class T(hid_win.Transport):
        def __init__(self):
            self._xlock = threading.RLock()

        def _exchange(self, data):
            order.append(("in", data))
            time.sleep(0.02)
            order.append(("out", data))
            return data

    t = T()
    ths = [threading.Thread(target=lambda d=d: t.exchange(d)) for d in (b"a", b"b", b"c")]
    [x.start() for x in ths]
    [x.join() for x in ths]
    assert [o[0] for o in order] == ["in", "out"] * 3
    assert all(order[i][1] == order[i + 1][1] for i in range(0, 6, 2))
