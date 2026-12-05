"""Tests du protocole S8 : trames d'écran, décodage HID, tables. Lancer : python -m pytest tests"""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import s8_hw as hw  # noqa: E402


def decode_frame(prev, frame):
    """Rejoue une trame (LITERAL / REPEAT / SKIP) sur l'image précédente."""
    out = prev.copy()
    i, pos = 16, 0
    while True:
        op = frame[i]
        n = int.from_bytes(frame[i + 1:i + 4], "big")
        i += 4
        if op == hw.OP_END:
            break
        if op == hw.OP_LITERAL:
            out[pos:pos + n] = np.frombuffer(frame[i:i + 4 * n], ">u4")
            i += 4 * n
        elif op == hw.OP_REPEAT:
            out[pos:pos + n] = int.from_bytes(frame[i:i + 4], "big")
            i += 4
        pos += n
    return out


# --- Trames de référence publiées par kontrol-s8-protocol ---

def test_trame_noire():
    f = hw.encode_frame(1, hw.rgb_to_pairs(Image.new("RGB", (480, 272))))
    assert f.hex(" ").upper() == ("84 00 01 60 00 00 00 00 00 00 00 00 01 E0 01 10 "
                                  "01 00 FF 00 00 00 00 00 03 00 00 00 40 00 01 00")


def test_trame_litteral_puis_repetition():
    img = Image.new("RGB", (480, 272))
    img.putpixel((0, 0), (255, 255, 255))
    img.putpixel((1, 0), (255, 255, 255))
    f = hw.encode_frame(0, hw.rgb_to_pairs(img))
    assert f.hex(" ").upper() == ("84 00 00 60 00 00 00 00 00 00 00 00 01 E0 01 10 "
                                  "00 00 00 01 FF FF FF FF 01 00 FE FF 00 00 00 00 "
                                  "03 00 00 00 40 00 00 00")


def test_trame_sans_changement():
    p = hw.rgb_to_pairs(Image.new("RGB", (480, 272), (10, 20, 30)))
    f = hw.encode_frame(0, p, p)
    assert f[16:20] == bytes([hw.OP_SKIP, 0x00, 0xFF, 0x00])
    assert len(f) == 28


def test_aller_retour_differentiel():
    rng = np.random.default_rng(1)
    a = rng.integers(0, 255, (272, 480, 3), dtype=np.uint8)
    b = a.copy()
    b[100:140, 200:330] = (242, 163, 58)
    b[5, 7] = (1, 2, 3)
    pa = hw.rgb_to_pairs(Image.fromarray(a))
    pb = hw.rgb_to_pairs(Image.fromarray(b))
    for prev in (None, pa):
        f = hw.encode_frame(0, pb, prev)
        assert hw.frame_coverage(f) == hw.PAIRS
        base = np.zeros_like(pb) if prev is None else prev
        assert np.array_equal(decode_frame(base, f), pb)


# --- Décodage HID ---

def test_bouton_encodeur_analogique():
    d = hw.InputDecoder()
    r1 = bytearray(41); r1[0] = 1
    r2 = bytearray(109); r2[0] = 2
    d.feed(bytes(r1)); d.feed(bytes(r2))            # premiers rapports : référence, sans événement
    play = hw.CONTROLS["BtnPlayButtonLeft"]
    r1[play["offset"]] |= play["mask"]
    assert ("BtnPlayButtonLeft", "button", 1) in d.feed(bytes(r1))
    r1[1] = (r1[1] & 0x0F) | (0x0F << 4)            # Browse gauche : 0 → 15 = un cran (sens inversé)
    assert ("EncBrowseKnobLeft", "encoder", 1) in d.feed(bytes(r1))
    fad = hw.CONTROLS["FadFader1Left"]
    r2[fad["offset"]], r2[fad["offset"] + 1] = 0xFF, 0x0F
    ev = d.feed(bytes(r2))
    assert ("FadFader1Left", "analog", 1.0) in ev


def test_position_touchstrip():
    d = hw.InputDecoder()
    r1 = bytearray(41); r1[0] = 1
    d.feed(bytes(r1))
    off = hw.CONTROLS["TstTouchstripLeft"]["offset"]
    r1[off] = 255
    assert ("TstTouchstripLeft", "analog", 1.0) in d.feed(bytes(r1))
    r1[off] = 0                                       # doigt levé : pas d'événement
    assert not [e for e in d.feed(bytes(r1)) if e[0] == "TstTouchstripLeft"]


# --- Tables ---

def test_pas_de_collision_de_bits():
    seen = {}
    for c in hw.SPEC["controls"]:
        if c["kind"] in ("button", "pad", "touch"):
            key = (c["report"], c["offset"], c["mask"])
            assert key not in seen, (c["id"], seen.get(key))
            seen[key] = c["id"]


def test_facade_coherente():
    for pid, c in hw.LAYOUT.items():
        for i in c["inputs"]:
            assert i["id"] in hw.CONTROLS, (pid, i["id"])
        led = c.get("led")
        if led and led["type"] in ("mono", "rgb"):
            n = 3 if led["type"] == "rgb" else 1
            assert led["offset"] + n <= hw.LedState.LEN[led["report"]], pid
        if led and led["type"] == "bar":
            assert max(led["offsets"]) < hw.LedState.LEN[led["report"]], pid


def test_barre_led():
    leds = hw.LedState()
    assert leds.set_bar("TstTouchstripLeft", 0.5)
    offs = hw.LEDS["TstTouchstripLeft"]["offsets"]
    lit = sum(1 for o in offs if leds.buf[0x80][o])
    assert lit == round(0.5 * len(offs))
