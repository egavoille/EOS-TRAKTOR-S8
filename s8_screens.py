# -*- coding: utf-8 -*-
"""Rendu des deux écrans 480×272 du S8 pour le pilotage Eos."""

import os
import time
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 480, 272

BG = (10, 12, 15)
PANEL = (24, 28, 34)
LINE = (44, 50, 60)
TXT = (230, 233, 237)
DIM = (130, 138, 150)
ACC = (242, 163, 58)     # orange
OK = (62, 196, 109)
BAD = (229, 72, 77)
BLUE = (74, 163, 255)
CMD = (255, 210, 122)


def _font(name, size):
    try:
        return ImageFont.truetype(os.path.join(HERE, "fonts", name), size)
    except Exception:
        return ImageFont.load_default()


F = {
    "h": _font("DejaVuSansCondensed-Bold.ttf", 15),
    "s": _font("DejaVuSansCondensed.ttf", 13),
    "sb": _font("DejaVuSansCondensed-Bold.ttf", 13),
    "m": _font("DejaVuSansCondensed.ttf", 17),
    "mb": _font("DejaVuSansCondensed-Bold.ttf", 18),
    "big": _font("DejaVuSansCondensed-Bold.ttf", 30),
    "cmd": _font("DejaVuSansMono-Bold.ttf", 22),
    "tiny": _font("DejaVuSansCondensed.ttf", 11),
}


def tw(d, text, font):
    return d.textlength(text, font=font)


def ellipsize(d, text, font, width):
    text = str(text or "")
    if tw(d, text, font) <= width:
        return text
    while text and tw(d, text + "…", font) > width:
        text = text[:-1]
    return text + "…"


def wrap(d, text, font, width):
    """Découpe en lignes (par mots, puis par caractères si un mot est trop long)."""
    lines, cur = [], ""
    for word in str(text or "").split(" "):
        cand = (cur + " " + word) if cur else word
        if tw(d, cand, font) <= width:
            cur = cand
            continue
        if cur:
            lines.append(cur)
        cur = word
        while tw(d, cur, font) > width:
            i = len(cur)
            while i > 1 and tw(d, cur[:i], font) > width:
                i -= 1
            lines.append(cur[:i])
            cur = cur[i:]
    if cur:
        lines.append(cur)
    return lines


def header(d, title, model, right_text=None):
    d.rectangle([0, 0, W, 26], fill=PANEL)
    d.text((10, 4), title, font=F["h"], fill=ACC)
    x = 10 + tw(d, title, F["h"]) + 14
    ok = model.get("eos_ok")
    d.ellipse([x, 9, x + 9, 18], fill=OK if ok else BAD)
    d.text((x + 15, 5), "Eos en ligne" if ok else "Eos absente", font=F["s"], fill=TXT if ok else BAD)
    rx = W - 10
    if model.get("shift"):
        bw = tw(d, "SHIFT", F["sb"]) + 14
        d.rounded_rectangle([rx - bw, 4, rx, 22], radius=4, fill=ACC)
        d.text((rx - bw + 7, 5), "SHIFT", font=F["sb"], fill=(20, 20, 20))
        rx -= bw + 8
    if right_text:
        t = ellipsize(d, right_text, F["s"], 170)
        d.text((rx - tw(d, t, F["s"]), 5), t, font=F["s"], fill=DIM)


def bar(d, x, y, w, h, val, color=ACC):
    d.rectangle([x, y, x + w, y + h], fill=LINE)
    if val is not None:
        v = max(0.0, min(1.0, float(val)))
        if v > 0:
            d.rectangle([x, y, x + int(w * v), y + h], fill=color)


def cells(d, model, side):
    """Bas d'écran : 4 colonnes = Knob 1-4 (haut) et Fader 1-4 (bas) sous l'écran."""
    y0 = 178
    d.line([0, y0 - 4, W, y0 - 4], fill=LINE)
    cw = W // 4
    data = model.get("cells", {}).get(side, [])
    for i in range(4):
        x = i * cw
        if i:
            d.line([x, y0, x, H], fill=LINE)
        for row in range(2):
            c = data[row * 4 + i] if len(data) > row * 4 + i else None
            yy = y0 + row * 47
            tag = ("K" if row == 0 else "F") + str(i + 1)
            d.text((x + 6, yy + 2), tag, font=F["tiny"], fill=DIM)
            if not c or not c.get("label"):
                d.text((x + 26, yy + 1), "—", font=F["s"], fill=LINE)
                continue
            col = BLUE if c.get("touched") else TXT
            d.text((x + 26, yy + 1), ellipsize(d, c["label"], F["sb"], cw - 32), font=F["sb"], fill=col)
            vt = c.get("text") or ""
            if vt:
                d.text((x + 6, yy + 18), ellipsize(d, vt, F["s"], cw - 12), font=F["s"], fill=DIM)
            if c.get("value") is not None:
                bar(d, x + 6, yy + 36, cw - 14, 5, c["value"], BLUE if c.get("touched") else ACC)


def render_left(model):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    user = model.get("user")
    header(d, "S8 → EOS", model, f"Utilisateur {user}" if user is not None else None)

    # Ligne de commande
    d.text((10, 32), "LIGNE DE COMMANDE", font=F["tiny"], fill=DIM)
    cmd = (model.get("cmdline") or "").strip()
    # Eos préfixe « LIVE : Cmd: » — on garde l'en-tête en petit et la commande en grand
    mode = ""
    for pre in ("LIVE :", "BLIND :", "PATCH :"):
        if cmd.upper().startswith(pre):
            mode, cmd = pre.rstrip(" :"), cmd[len(pre):].strip()
            break
    if cmd.lower().startswith("cmd:"):
        cmd = cmd[4:].strip()
    if mode:
        mw = tw(d, mode, F["sb"]) + 12
        d.rounded_rectangle([W - 10 - mw, 30, W - 10, 46], radius=3, fill=BLUE if mode == "BLIND" else LINE)
        d.text((W - 10 - mw + 6, 31), mode, font=F["sb"], fill=TXT)
    err = "error" in cmd.lower()
    lines = wrap(d, cmd, F["cmd"], W - 24)[-3:] or [""]
    y = 52
    for ln in lines:
        d.text((12, y), ln, font=F["cmd"], fill=BAD if err else CMD)
        y += 28
    # curseur
    last = lines[-1]
    cx = 12 + tw(d, last, F["cmd"]) + 3
    if int(time.time() * 2) % 2 == 0 and cx < W - 10:
        d.rectangle([cx, y - 26, cx + 11, y - 5], fill=CMD)

    # Sélection
    d.line([0, 140, W, 140], fill=LINE)
    d.text((10, 146), "SÉLECTION", font=F["tiny"], fill=DIM)
    chan = model.get("chan") or "—"
    d.text((80, 143), ellipsize(d, chan, F["mb"], W - 90), font=F["mb"], fill=TXT)

    # Toast (dernière action)
    toast, ts = model.get("toast") or ("", 0)
    if toast and time.time() - ts < 2.0:
        t = ellipsize(d, toast, F["sb"], W - 40)
        bw = tw(d, t, F["sb"]) + 20
        d.rounded_rectangle([W - 10 - bw, 112, W - 10, 134], radius=5, fill=PANEL, outline=ACC)
        d.text((W - bw, 115), t, font=F["sb"], fill=ACC)

    cells(d, model, "left")
    return img


def render_right(model):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    header(d, "CUES", model, model.get("show") or time.strftime("%H:%M:%S"))

    pct = model.get("cue_pct")
    d.text((10, 32), "EN COURS", font=F["tiny"], fill=DIM)
    act = model.get("cue_active") or "—"
    d.text((10, 44), ellipsize(d, act, F["big"], W - 20), font=F["big"], fill=TXT)
    bar(d, 10, 82, W - 20, 6, pct if pct is not None else 0, OK if (pct or 0) >= 0.999 else ACC)
    if pct is not None:
        d.text((W - 10 - tw(d, f"{pct*100:.0f} %", F["tiny"]), 32), f"{pct*100:.0f} %", font=F["tiny"], fill=DIM)

    d.text((10, 94), "SUIVANT", font=F["tiny"], fill=DIM)
    d.text((10, 106), ellipsize(d, model.get("cue_pending") or "—", F["m"], W - 20), font=F["m"], fill=ACC)

    # Roues actives (paramètres des appareils sélectionnés)
    d.line([0, 132, W, 132], fill=LINE)
    wheels = [w for w in (model.get("wheels") or []) if w][:6]
    if wheels:
        for i, wt in enumerate(wheels):
            col, row = i % 3, i // 3
            x, y = 10 + col * 156, 138 + row * 18
            d.text((x, y), ellipsize(d, wt, F["s"], 150), font=F["s"], fill=TXT)
    else:
        d.text((10, 140), "Aucun paramètre actif", font=F["s"], fill=DIM)

    cells(d, model, "right")
    return img


def render(screen, model):
    return render_left(model) if screen == 0 else render_right(model)


# ---------------------------------------------------------------------------
# Écran d'accueil (splash) : image fixe ou GIF animé, ajusté en 480×272
# ---------------------------------------------------------------------------

def load_splash(path, hold=2.0, strict=False):
    """Retourne [(image 480×272, durée en s), …]. La dernière image est tenue `hold` secondes."""
    if not path or not os.path.exists(path):
        return []
    try:
        src = Image.open(path)
    except Exception:
        if strict:
            raise
        return []
    n = getattr(src, "n_frames", 1)
    frames = []
    for i in range(n):
        src.seek(i)
        dur = (src.info.get("duration") or 100) / 1000.0
        rgb = src.convert("RGB")
        # fond = couleur du coin haut-gauche (blanc pour le logo EOS TRAKTOR)
        bg = rgb.getpixel((0, 0))
        k = min(W / rgb.width, H / rgb.height)
        fit = rgb.resize((max(1, round(rgb.width * k)), max(1, round(rgb.height * k))), Image.LANCZOS)
        canvas = Image.new("RGB", (W, H), bg)
        canvas.paste(fit, ((W - fit.width) // 2, (H - fit.height) // 2))
        frames.append([canvas, dur])
    # GIF : la 1re image est souvent la vignette (logo final) → l'animation commence à la 2e
    if len(frames) > 2:
        frames = frames[1:]
    if frames:
        frames[-1][1] += hold
    return [tuple(f) for f in frames]


# ---------------------------------------------------------------------------
# Veille : personnage qui traverse les deux écrans
# ---------------------------------------------------------------------------

def load_sprites(folder, pattern="marche_", height=150):
    """Charge la marche et les attitudes d'arrêt (sprites/animations.json).
    Toutes les images partagent la même échelle : `height` = hauteur du canevas de marche.
    Retourne {"walk": (droite, gauche), "pauses": [{"name", "frames": (droite, gauche), "fps", "hold"}]}."""
    import glob, json
    meta = {"walk": {"prefix": pattern}, "pauses": []}
    mpath = os.path.join(folder, "animations.json")
    if os.path.exists(mpath):
        try:
            meta = json.load(open(mpath, encoding="utf-8"))
        except Exception:
            pass

    def load(prefix, k=None):
        ims = []
        for f in sorted(glob.glob(os.path.join(folder, prefix + "*.png"))):
            try:
                ims.append(Image.open(f).convert("RGBA"))
            except Exception:
                pass
        return ims

    walk = load(meta["walk"].get("prefix", pattern))
    if not walk:
        return {"walk": ([], []), "pauses": []}
    k = height / float(meta["walk"].get("ref_height") or walk[0].height)

    def scale(ims):
        right = [im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS) for im in ims]
        return right, [im.transpose(Image.FLIP_LEFT_RIGHT) for im in right]

    out = {"walk": scale(walk), "pauses": []}
    for pz in meta.get("pauses", []):
        ims = load(pz["prefix"])
        if ims:
            out["pauses"].append({"name": pz.get("name", pz["prefix"]), "frames": scale(ims),
                                  "fps": float(pz.get("fps", 6)), "hold": float(pz.get("hold", 0.8))})
    return out


def dim_image(img, factor=0.3):
    return Image.eval(img, lambda v: int(v * factor))


def compose_walker(base_imgs, sprite, x, y_bottom=None):
    """Colle le sprite sur les deux écrans vus comme une seule bande de 960 px (x = bord gauche)."""
    out = []
    y = max(0, (y_bottom if y_bottom is not None else H - 4) - sprite.height)
    for s, base in enumerate(base_imgs):
        img = base.copy()
        sx = int(round(x)) - s * W
        if -sprite.width < sx < W:
            img.paste(sprite, (sx, y), sprite)
        out.append(img)
    return out
