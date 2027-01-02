"""The screen's built-in pages: which are on, and the extra data they need (weather, notification counts, now playing).

`tab` is the Qt theme bridge (it has o)."""
from . import looks, screenextras as X, settings

PAGES = (("bp_system", "System information"), ("bp_weather", "Weather"), ("bp_notif", "Notifications"),
         ("bp_media", "Now playing"), ("bp_timer", "Timer and Pomodoro"), ("bp_pet", "Typing pet"))


def page_mask(o) -> int:
    return (sum(1 << i for i, (k, _) in enumerate(PAGES) if o.get(k)) | (0x40 if o.get("bp_spectrum") else 0)   # bit 6: the audio spectrum
            | (0x80 if o.get("bp_calendar") else 0) | (0x100 if o.get("bp_layers") else 0) | (0x200 if o.get("bp_links") else 0))


def toast_flags(o) -> int:
    return (1 if o.get("toast_layer") else 0) | (2 if o.get("toast_battery") else 0)


def pages(o) -> bytes:
    return X.pages_frame(page_mask(o), toast_flags(o), looks.spectrum_colours(o), (o.get("bp_menu", 0), o.get("bp_icons", 0)), o.get("bp_look", looks.GLASS))


def attach(tab, collector):
    """Give the live feed its extra sources, driven by the card's checkboxes (read every second)."""
    city = lambda: tab.o.get("x_city") or settings.load().get("weather_city", "")
    tab.x_sources = {"weather": X.WeatherSource(city), "notif": X.PaneSource(), "media": X.MediaSource()}
    tab.x_sources["media"].options = tab.x_sources["notif"].options = lambda: tab.o

    class Live(list):                                   # the enabled sources only
        def __iter__(self):
            for key in ("media", "notif"):
                if not tab.o.get("x_" + key):
                    tab.x_sources[key].stop()           # unticked: end its helper process
            return iter([src for key, src in tab.x_sources.items() if tab.o.get("x_" + key)])
    collector.extras = Live()
    collector.periodic = lambda: [pages(tab.o)]


def stop(tab):
    for key in ("media", "notif"):
        src = getattr(tab, "x_sources", {}).get(key)
        if src is not None:
            src.close()
