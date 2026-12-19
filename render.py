"""Turn a reef + path + belief into an RGB image. Fast enough for live play."""
import numpy as np
import params as P

# muted seabed palette, indexed by habitat
HAB_RGB = np.array([
    [ 28,  42,  66],   # crevice    - dark
    [ 38,  58,  86],   # overhang
    [ 52,  86, 104],   # coral_head
    [ 72, 104, 112],   # rubble
    [ 64, 104,  88],   # seagrass
    [148, 164, 150],   # sand       - pale
], dtype=np.float32)

HEAT = np.array([[0, 0, 0], [120, 60, 20], [220, 130, 20], [255, 214, 90]],
                dtype=np.float32)
# cleared ground (searched, nothing found) vs promising ground
COLD_RGB = np.array([40, 70, 130], dtype=np.float32)
PATH_RGB = np.array([130, 200, 255], dtype=np.float32)
ROBOT_RGB = np.array([255, 255, 255], dtype=np.float32)
FISH_RGB = np.array([235, 90, 110], dtype=np.float32)
CAUGHT_RGB = np.array([120, 255, 170], dtype=np.float32)


def _heat_colour(x):
    """x in 0..1 -> rgb, via the 4-stop ramp above."""
    x = np.clip(x, 0, 1) * (len(HEAT) - 1)
    lo = np.floor(x).astype(int)
    hi = np.minimum(lo + 1, len(HEAT) - 1)
    f = (x - lo)[..., None]
    return HEAT[lo] * (1 - f) + HEAT[hi] * f


def frame(reef, path, pos, belief=None, caught_cells=(), show_fish=True,
          scale=7, belief_strength=0.75, mode="learned"):
    """mode: 'belief' draws the raw map (which starts as a recolour of the
    habitat); 'learned' draws how far each cell has moved from its starting
    guess, so the panel starts blank and fills in as the robot works."""
    n = reef.n
    img = HAB_RGB[reef.habitat].copy()

    if belief is not None and mode == "belief":
        b = belief.p
        norm = b / (np.percentile(b, 99.5) + 1e-9)
        heat = _heat_colour(norm)
        a = np.clip(norm, 0, 1)[..., None] * belief_strength
        img = img * (1 - a) + heat * a

    elif belief is not None and mode == "learned":
        # log-ratio against the starting prior: how much has this cell moved?
        ratio = np.log((belief.p + 1e-6) / (belief.prior + 1e-6))
        up = np.clip(ratio / 1.2, 0, 1)          # now likelier than we thought
        down = np.clip(-ratio / 3.0, 0, 1)       # searched and cleared
        warm = _heat_colour(up)
        a_up = (up ** 0.7)[..., None] * 0.95
        a_dn = (down ** 0.7)[..., None] * 0.80
        img = img * (1 - a_dn) + COLD_RGB * a_dn
        img = img * (1 - a_up) + warm * a_up

    if show_fish and reef.fish:
        f = np.array(list(reef.fish))
        img[f[:, 0], f[:, 1]] = img[f[:, 0], f[:, 1]] * 0.25 + FISH_RGB * 0.75

    if len(path) > 1:
        p = np.array(path[-4000:])
        img[p[:, 0], p[:, 1]] = img[p[:, 0], p[:, 1]] * 0.45 + PATH_RGB * 0.55

    for c in caught_cells:
        img[c[0], c[1]] = CAUGHT_RGB

    if pos is not None:
        r0, c0 = pos
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                r, c = r0 + dr, c0 + dc
                if 0 <= r < n and 0 <= c < n:
                    img[r, c] = ROBOT_RGB

    img = np.repeat(np.repeat(img, scale, 0), scale, 1)
    return np.clip(img, 0, 255).astype(np.uint8)


def strip(frames, gap=10):
    """Glue panels side by side with a dark gutter."""
    h = frames[0].shape[0]
    sep = np.full((h, gap, 3), 12, dtype=np.uint8)
    out = []
    for i, f in enumerate(frames):
        if i:
            out.append(sep)
        out.append(f)
    return np.concatenate(out, axis=1)
