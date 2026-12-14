"""Image loading, FPS cap, frame sampling and resize to 320x172."""
from .protocol import WIDTH, HEIGHT, MAX_FRAMES, rgb565_from_rgb

MAX_FPS = 60.0
MODES = ("Fill (crop)", "Fit (black bars)", "Stretch")


def sample_indices(n: int, max_frames: int = MAX_FRAMES):
    """Evenly sample indices (same rule as the phone app / original tool)."""
    if n <= max_frames:
        return list(range(n))
    step = n / max_frames
    return [int(i * step) for i in range(max_frames)]


def source_fps(durations_ms):
    """Average FPS from per-frame durations in ms; None for stills / no timing."""
    if len(durations_ms) < 2:
        return None
    total = sum(max(d, 1) for d in durations_ms)
    return len(durations_ms) * 1000.0 / total


def cap_fps_indices(n: int, fps, max_fps: float = MAX_FPS):
    """Indices to keep so the rate is <= max_fps (drop frames evenly). Applied first."""
    if fps is None or fps <= max_fps or n < 2:
        return list(range(n))
    keep = max(1, int(n * max_fps / fps))
    return [int(i * n / keep) for i in range(keep)]


def cover_crop_box(w: int, h: int):
    """Return (new_w, new_h, left, top): scale to cover WIDTHxHEIGHT, centre crop."""
    scale = max(WIDTH / w, HEIGHT / h)
    nw, nh = max(WIDTH, round(w * scale)), max(HEIGHT, round(h * scale))
    return nw, nh, (nw - WIDTH) // 2, (nh - HEIGHT) // 2


def contain_size(w: int, h: int):
    """Size that fits inside WIDTHxHEIGHT keeping aspect ratio."""
    scale = min(WIDTH / w, HEIGHT / h)
    return max(1, min(WIDTH, round(w * scale))), max(1, min(HEIGHT, round(h * scale)))


def fit_frame(img, mode: str = MODES[0]):
    """PIL image -> RGB 320x172 PIL image using the chosen mode."""
    from PIL import Image
    img = img.convert("RGB")
    if mode == "Stretch":
        return img.resize((WIDTH, HEIGHT))
    if mode == "Fit (black bars)":
        nw, nh = contain_size(*img.size)
        out = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))
        out.paste(img.resize((nw, nh)), ((WIDTH - nw) // 2, (HEIGHT - nh) // 2))
        return out
    nw, nh, l, t = cover_crop_box(*img.size)
    return img.resize((nw, nh)).crop((l, t, l + WIDTH, t + HEIGHT))


class Source:
    """A loaded image/GIF: raw frames plus info. Call frames_for(mode) for upload frames."""

    def __init__(self, path):
        from PIL import Image, ImageSequence
        with Image.open(path) as im:
            self.size = im.size
            self.raw, self.durations = [], []
            for f in ImageSequence.Iterator(im):
                self.raw.append(f.copy())
                self.durations.append(f.info.get("duration", 100) or 100)
        self.count = len(self.raw)
        self.fps = source_fps(self.durations)
        # 1) FPS cap, 2) the stock screen's limit of MAX_FRAMES (the OpenZoom screen firmware takes all of them)
        keep = cap_fps_indices(self.count, self.fps)
        sel = sample_indices(len(keep))
        self.keep = keep
        self.indices = [keep[i] for i in sel]
        self.after_cap = len(keep)

    def frames_for(self, mode: str = MODES[0]):
        return [fit_frame(self.raw[i], mode) for i in self.indices]

    def all_frames_for(self, mode: str = MODES[0]):
        """Every frame left after the FPS cap (for the OpenZoom screen firmware)."""
        return [fit_frame(self.raw[i], mode) for i in self.keep]

    def all_delays_ms(self):
        """Display time of each frame of all_frames_for: its own duration plus those of frames the cap dropped."""
        if self.count == 1:
            return [1000]
        ends = self.keep[1:] + [self.count]
        return [sum(max(d, 10) for d in self.durations[a:b]) for a, b in zip(self.keep, ends)]


def to_rgb565(frame) -> bytes:
    return rgb565_from_rgb(frame.convert("RGB").tobytes())
