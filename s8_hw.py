# -*- coding: utf-8 -*-
"""
Couche matériel du Traktor Kontrol S8 en accès direct (sans Traktor, sans mode MIDI).

- IF5 (HID)  : lecture des contrôles (reports 1 et 2), écriture des LED (reports 0x80/0x81/0x82),
               feature report 0xF8 (initialisation des écrans)
- IF6 (bulk) : deux écrans 480×272 RGB565 big-endian, EP 0x04

Format et tables : kontrol-s8-protocol (gusgustavodj), CC BY 4.0.
"""

import json
import os
import struct
import sys
import threading
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = json.load(open(os.path.join(HERE, "s8_controls.json"), encoding="utf-8"))
CONTROLS = {c["id"]: c for c in SPEC["controls"]}
PALETTE = SPEC["pad_palette"]
# Façade physique (Atlas) : contrôle physique → entrées HID + LED
try:
    LAYOUT = json.load(open(os.path.join(HERE, "s8_layout.json"), encoding="utf-8"))["controls"]
except Exception:
    LAYOUT = {}
LEDS = dict(SPEC["leds"])                       # entrée HID → LED (mono / rgb / bar)
INPUT_TO_PHYS = {}                              # entrée HID → contrôle physique
for _pid, _c in LAYOUT.items():
    for _i in _c["inputs"]:
        INPUT_TO_PHYS[_i["id"]] = _pid
        if _c.get("led") and _c["led"]["type"] in ("mono", "rgb", "bar"):
            LEDS[_i["id"]] = _c["led"]
VID, PID = SPEC["vid"], SPEC["pid"]
W, H = 480, 272

try:
    import hid  # paquet pip « hidapi »
except Exception:
    hid = None
try:
    import usb.core
    import usb.util
except Exception:
    usb = None
try:
    import libusb_package
except Exception:
    libusb_package = None


# ---------------------------------------------------------------------------
# Décodage des rapports d'entrée
# ---------------------------------------------------------------------------

class InputDecoder:
    """Compare chaque rapport au précédent et produit des événements.

    Événement : (control_id, kind, valeur)
      button/pad/touch → valeur 1 (appui) / 0 (relâché)
      analog           → valeur 0..1 (12 bits)
      encoder          → valeur = nombre de crans signé
    """

    ANALOG_MAX = 4095
    ANALOG_DEADBAND = 6          # ~0,15 % : évite le bruit des potentiomètres

    def __init__(self):
        self.by_report = {}
        for c in CONTROLS.values():
            self.by_report.setdefault(c["report"], []).append(c)
        self.prev = {}           # id → valeur brute
        self.primed = set()      # reports déjà vus une fois (pas d'événement au premier)

    @staticmethod
    def raw_value(c, data):
        o = c["offset"]
        if o + (1 if c["kind"] != "analog" else 2) > len(data):
            return None
        if c["kind"] == "analog":
            return data[o] | (data[o + 1] << 8)
        if c["kind"] == "strip":
            return data[o]
        if c["kind"] == "encoder":
            return (data[o] & c["mask"]) >> c["shift"]
        return 1 if data[o] & c["mask"] else 0

    def feed(self, data):
        if not data:
            return []
        rid = data[0]
        ctrls = self.by_report.get(rid)
        if not ctrls:
            return []
        events = []
        first = rid not in self.primed
        for c in ctrls:
            v = self.raw_value(c, data)
            if v is None:
                continue
            cid = c["id"]
            old = self.prev.get(cid)
            if old is None or first:
                self.prev[cid] = v
                if c["kind"] == "analog" and not first:
                    events.append((cid, "analog", min(1.0, v / self.ANALOG_MAX)))
                continue
            if v == old:
                continue
            k = c["kind"]
            if k == "strip":
                self.prev[cid] = v
                if v >= c.get("min", 2):          # 0 = doigt levé
                    lo, hi = c.get("min", 2), c.get("max", 255)
                    events.append((cid, "analog", min(1.0, max(0.0, (v - lo) / (hi - lo)))))
                continue
            if k == "analog":
                if abs(v - old) < self.ANALOG_DEADBAND and v not in (0,) and v < self.ANALOG_MAX - 20:
                    continue
                self.prev[cid] = v
                events.append((cid, "analog", min(1.0, max(0.0, v / self.ANALOG_MAX))))
            elif k == "encoder":
                m = c["mod"]
                d = (v - old) % m
                if d > m // 2:
                    d -= m
                self.prev[cid] = v
                if d:
                    events.append((cid, "encoder", d * c.get("sign", 1)))
            else:
                self.prev[cid] = v
                events.append((cid, k, v))
        self.primed.add(rid)
        return events


# ---------------------------------------------------------------------------
# LED
# ---------------------------------------------------------------------------

class LedState:
    LEN = {0x80: 119, 0x81: 119, 0x82: 74}
    OFF, DIM, ON = 0x00, 0x14, 0x7F

    def __init__(self):
        self.buf = {r: bytearray([r] + [0] * (n - 1)) for r, n in self.LEN.items()}
        self.dirty = set(self.buf)
        self.lock = threading.Lock()

    def set_raw(self, report, offset, value):
        with self.lock:
            b = self.buf.get(report)
            if b is None or not (0 < offset < len(b)):
                return
            value &= 0xFF
            if b[offset] != value:
                b[offset] = value
                self.dirty.add(report)

    def set_control(self, cid, level, color=None):
        """level : 'off' | 'dim' | 'on'. color : nom de la palette pour les pads."""
        led = LEDS.get(cid)
        if not led or led["type"] == "bar":
            return False
        if led["type"] == "rgb":
            rgb = PALETTE.get(color or "WHITE", PALETTE["WHITE"])
            k = {"off": 0, "dim": 0.5, "on": 1.0}[level]   # valeurs de palette documentées = « on »
            for i in range(3):
                self.set_raw(led["report"], led["offset"] + i, int(round(rgb[i] * k)))
        else:
            self.set_raw(led["report"], led["offset"], {"off": self.OFF, "dim": self.DIM, "on": self.ON}[level])
        return True

    def set_bar(self, cid, frac, level_on=0x7F, level_off=0x00):
        """Barre de LED (touchstrip) : allume la proportion `frac` (0..1)."""
        led = LEDS.get(cid)
        if not led or led["type"] != "bar":
            return False
        offs = led["offsets"]
        n = int(round(max(0.0, min(1.0, frac)) * len(offs)))
        for k, o in enumerate(offs):
            self.set_raw(led["report"], o, level_on if k < n else level_off)
        return True

    def set_addr(self, addr, level):
        """addr « 80:33 » (report hex : offset avec Report ID) pour les LED non répertoriées."""
        try:
            r, o = addr.split(":")
            self.set_raw(int(r, 16), int(o), {"off": self.OFF, "dim": self.DIM, "on": self.ON}[level])
            return True
        except Exception:
            return False

    def take_dirty(self):
        with self.lock:
            out = [bytes(self.buf[r]) for r in sorted(self.dirty)]
            self.dirty.clear()
            return out


# ---------------------------------------------------------------------------
# Encodeur de trames écran (RGB565 BE, LITERAL / REPEAT / SKIP)
# ---------------------------------------------------------------------------

OP_LITERAL, OP_REPEAT, OP_SKIP, OP_END = 0x00, 0x01, 0x02, 0x03
PAIRS = W * H // 2   # 0xFF00


def rgb_to_pairs(img_rgb, swap_rb=False):
    """Image PIL RGB 480×272 → tableau uint32 de 65280 paires (pixel0<<16 | pixel1)."""
    a = np.asarray(img_rgb, dtype=np.uint16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    if swap_rb:
        r, b = b, r
    p = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
    p = p.reshape(-1).astype(np.uint32)
    return (p[0::2] << 16) | p[1::2]


def encode_frame(screen, pairs, prev=None, min_repeat=3):
    """Construit une trame complète. Les paires inchangées depuis `prev` sont sautées (SKIP)."""
    out = bytearray(struct.pack(">BBBB4xHHHH", 0x84, 0x00, screen, 0x60, 0, 0, W, H))
    n = len(pairs)
    changed = np.ones(n, dtype=bool) if prev is None else (pairs != prev)
    if not changed.any():
        out += struct.pack(">I", (OP_SKIP << 24) | n)
    else:
        # bornes des segments : changement de valeur ou de statut « modifié »
        # (les zones inchangées ne sont coupées que par le statut, pas par la valeur)
        both = changed[1:] & changed[:-1]
        cut = np.flatnonzero((changed[1:] != changed[:-1]) | (both & (pairs[1:] != pairs[:-1]))) + 1
        starts = np.concatenate(([0], cut))
        ends = np.concatenate((cut, [n]))
        lit_start = None

        def flush_literal(upto):
            nonlocal lit_start
            if lit_start is not None and upto > lit_start:
                cnt = upto - lit_start
                out.extend(struct.pack(">I", (OP_LITERAL << 24) | cnt))
                out.extend(pairs[lit_start:upto].astype(">u4").tobytes())
            lit_start = None

        for s, e in zip(starts.tolist(), ends.tolist()):
            ln = e - s
            if not changed[s]:
                flush_literal(s)
                out += struct.pack(">I", (OP_SKIP << 24) | ln)
            elif ln >= min_repeat:
                flush_literal(s)
                out += struct.pack(">II", (OP_REPEAT << 24) | ln, int(pairs[s]))
            else:
                if lit_start is None:
                    lit_start = s
        flush_literal(n)
    out += bytes([OP_END, 0, 0, 0, 0x40, 0x00, screen, 0x00])
    return bytes(out)


def frame_coverage(frame):
    """Vérifie une trame : renvoie le nombre de paires couvertes (doit valoir 0xFF00)."""
    i, total = 16, 0
    while i < len(frame):
        op = frame[i]
        cnt = int.from_bytes(frame[i + 1:i + 4], "big")
        i += 4
        if op == OP_END:
            break
        total += cnt
        if op == OP_LITERAL:
            i += 4 * cnt
        elif op == OP_REPEAT:
            i += 4
    return total


# ---------------------------------------------------------------------------
# Lien USB
# ---------------------------------------------------------------------------

class S8Device:
    """Ouvre l'IF5 (hidapi) et l'IF6 (libusb). Chacun est optionnel."""

    def __init__(self, log=print):
        self.log = log
        self.hid = None
        self.usbdev = None          # pyusb (Mac/Linux) ou WinUsbPipe (Windows)
        self.usb_kind = None
        self.lock = threading.Lock()

    # ---- HID ----
    @staticmethod
    def find_hid_path():
        if hid is None:
            return None
        cands = [d for d in hid.enumerate(VID, PID)]
        if not cands:
            return None
        for d in cands:
            if d.get("interface_number") == SPEC["hid_interface"]:
                return d["path"]
        return cands[0]["path"]

    def open_hid(self):
        if hid is None:
            self.log("⚠ Module hidapi absent (pip install hidapi)")
            return False
        path = self.find_hid_path()
        if not path:
            self.log("⚠ S8 introuvable en HID (USB branché ? alimentation ?)")
            return False
        try:
            d = hid.device()
            d.open_path(path)
            d.set_nonblocking(False)
            self.hid = d
            self.log("HID S8 ouvert")
            return True
        except Exception as e:
            self.log(f"⚠ Ouverture HID impossible : {e} — l'agent NI garde peut-être le S8")
            return False

    def read(self, timeout_ms=50):
        if not self.hid:
            return None
        try:
            r = self.hid.read(128, timeout_ms)
            return bytes(r) if r else b""
        except Exception as e:
            self.log(f"⚠ Lecture HID : {e}")
            self.close_hid()
            return None

    def write_report(self, data):
        if not self.hid:
            return False
        try:
            with self.lock:
                self.hid.write(data)
            return True
        except Exception as e:
            self.log(f"⚠ Écriture LED : {e}")
            return False

    def send_f8(self, byte8=0x64):
        if not self.hid:
            return False
        p = list(SPEC["f8_init"])
        p[8] = byte8 & 0xFF
        try:
            with self.lock:
                self.hid.send_feature_report(p)
            return True
        except Exception as e:
            self.log(f"⚠ Feature F8 : {e}")
            return False

    def close_hid(self):
        try:
            if self.hid:
                self.hid.close()
        except Exception:
            pass
        self.hid = None

    # ---- Écrans ----
    def open_display(self):
        if sys.platform.startswith("win"):
            try:
                import s8_winusb
                pipe, msg = s8_winusb.open_s8_display()
            except Exception as e:
                pipe, msg = None, repr(e)
            if pipe:
                self.usbdev, self.usb_kind = pipe, "winusb"
                self.log("Écrans S8 ouverts (" + msg.split(" :")[0] + ")")
                return True
            self.log(f"⚠ WinUSB direct indisponible : {msg} — essai via libusb")
        if usb is None:
            self.log("⚠ Module pyusb absent : écrans désactivés")
            return False
        backend = None
        if libusb_package is not None:
            try:
                backend = libusb_package.get_libusb1_backend()
            except Exception:
                backend = None
        try:
            dev = usb.core.find(idVendor=VID, idProduct=PID, backend=backend)
        except Exception as e:
            self.log(f"⚠ libusb : {e}")
            return False
        if dev is None:
            self.log("⚠ S8 introuvable via libusb")
            return False
        ifn = SPEC["display_interface"]
        try:
            try:
                if dev.is_kernel_driver_active(ifn):
                    dev.detach_kernel_driver(ifn)
            except Exception:
                pass
            usb.util.claim_interface(dev, ifn)
            self.usbdev, self.usb_kind = dev, "libusb"
            self.log("Écrans S8 (IF6) ouverts")
            return True
        except Exception as e:
            self.log(f"⚠ Interface écrans (IF6) indisponible : {e}. "
                     "Mac : arrêter l'agent NI. Windows : pilote WinUSB sur « Traktor Kontrol S8 BD » (MI_06) avec Zadig.")
            return False

    def write_frame(self, frame):
        if not self.usbdev:
            return False
        try:
            if self.usb_kind == "winusb":
                self.usbdev.write(frame)
            else:
                self.usbdev.write(SPEC["display_ep"], frame, timeout=2000)
            return True
        except Exception as e:
            self.log(f"⚠ Envoi écran : {e}")
            self.close_display()
            return False

    def close_display(self):
        try:
            if self.usbdev and self.usb_kind == "winusb":
                self.usbdev.close()
            elif self.usbdev:
                usb.util.release_interface(self.usbdev, SPEC["display_interface"])
                usb.util.dispose_resources(self.usbdev)
        except Exception:
            pass
        self.usbdev = None

    def close(self):
        self.close_hid()
        self.close_display()
