#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
S8 → EOS  v2  —  Traktor Kontrol S8 en accès direct (HID + écrans) → ETC Eos en OSC.

Lancement :  python3 s8_eos_bridge.py   puis http://localhost:8080
Options   :  --port 8080  --no-browser  --config fichier.json  --sim (sans matériel)
"""

import argparse
import copy
import io
import json
import os
import socket
import subprocess
import sys
import threading
import time
import uuid
import random
import webbrowser

import numpy as np
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pythonosc.udp_client import SimpleUDPClient
from pythonosc.dispatcher import Dispatcher
from pythonosc.osc_server import ThreadingOSCUDPServer

import s8_hw as hw
import s8_screens as screens

HERE = os.path.dirname(os.path.abspath(__file__))
VERSION = "2.4"

ACTIONS = {
    "key":    "Touche Eos (/eos/key/…)",
    "fader":  "Fader OSC (/eos/fader/banque/n)",
    "fire":   "Fader OSC : bump (/…/fire)",
    "sub":    "Submaster (/eos/sub/n)",
    "wheel":  "Roue paramètre (/eos/wheel/…)",
    "param":  "Paramètre absolu (/eos/param/…)",
    "newcmd": "Commande (efface puis tape)",
    "cmd":    "Commande (ajoute à la ligne)",
    "osc":    "OSC libre",
    "shift":  "Modificateur SHIFT",
}
CONT = {"fader", "sub", "param", "osc"}         # actions à valeur continue


# ---------------------------------------------------------------------------
# Modèle par défaut
# ---------------------------------------------------------------------------

def _m(label, src, action, target="", **kw):
    d = {"id": uuid.uuid4().hex[:8], "label": label, "src": src, "layer": "normal",
         "action": action, "target": target, "scale": 1.0, "min": 0.0, "max": 1.0,
         "led": True, "color": "WHITE", "led_addr": ""}
    d.update(kw)
    return d


def default_mappings():
    M = [
        _m("SHIFT", "BtnShiftButtonLeft", "shift"),
        _m("SHIFT", "BtnShiftButtonRight", "shift"),
        # Deck gauche : programmation
        _m("GO", "BtnPlayButtonLeft", "key", "go_0"),
        _m("STOP", "BtnCueButtonLeft", "key", "stop"),
        _m("Intensité", "EndKnob1Left", "wheel", "intensity", scale=100),
        _m("Pan", "EndKnob2Left", "wheel", "pan", scale=100),
        _m("Tilt", "EndKnob3Left", "wheel", "tilt", scale=100),
        _m("Zoom", "EndKnob4Left", "wheel", "zoom", scale=100),
        _m("Intensité", "EncBrowseKnobLeft", "wheel", "intensity", scale=1),
        _m("Intens. fine", "EncLoopKnobLeft", "wheel", "fine/intensity", scale=1),
        _m("Full", "BtnBrowseKnobLeft", "key", "full"),
    ]
    for i in range(1, 5):
        M.append(_m(f"Fader 1/{i}", f"FadFader{i}Left", "fader", f"1/{i}"))
        M.append(_m(f"Bump 1/{i}", f"BtnOnButton{i}Left", "fire", f"1/{i}"))
    colors = ["RED", "ORANGE", "YELLOW", "GREEN", "CYAN", "BLUE", "VIOLET", "MAGENTA"]
    for i in range(1, 9):
        M.append(_m(f"Chan {i}", f"BtnPad{i}Left", "newcmd", f"Chan {i}#", color=colors[i - 1]))
    # Deck droit : restitution + pavé
    M += [
        _m("GO", "BtnPlayButtonRight", "key", "go_0"),
        _m("STOP", "BtnCueButtonRight", "key", "stop"),
        _m("BACK", "BtnCueButtonRight", "key", "back", layer="shift"),
        _m("Next", "BtnSyncButtonRight", "key", "next"),
        _m("Last", "BtnHotcueButtonRight", "key", "last"),
        _m("Edge", "EndKnob1Right", "wheel", "edge", scale=100),
        _m("Iris", "EndKnob2Right", "wheel", "iris", scale=100),
        _m("Focus", "EndKnob3Right", "wheel", "focus", scale=100),
        _m("CTO", "EndKnob4Right", "wheel", "cto", scale=100),
        _m("Enter", "BtnBrowseKnobRight", "key", "enter"),
    ]
    for i in range(1, 5):
        M.append(_m(f"Fader 1/{i+4}", f"FadFader{i}Right", "fader", f"1/{i+4}"))
        M.append(_m(f"Bump 1/{i+4}", f"BtnOnButton{i}Right", "fire", f"1/{i+4}"))
    for i, (lbl, key, col) in enumerate([("At", "at", "WHITE"), ("Thru", "thru", "WHITE"),
                                         ("Full", "full", "GREEN"), ("Out", "out", "RED"),
                                         ("+", "+", "WHITE"), ("-", "-", "WHITE"),
                                         ("Clear", "clear_cmd", "ORANGE"), ("Enter", "enter", "BLUE")], 1):
        M.append(_m(lbl, f"BtnPad{i}Right", "key", key, color=col))
    # Mixer
    for i, ch in enumerate("ABCD", 1):
        M.append(_m(f"Sub {i}", f"FadLinefader{ch}Mixer", "sub", str(i)))
    M.append(_m("Sub 5", "XfdCrossfaderMixer", "sub", "5"))
    return M


DEFAULT_CONFIG = {
    "eos_ip": "10.101.100.101",
    "eos_port": 8000,
    "local_port": 8001,
    "eos_user": 5,
    "fader_count": 10,
    "screens": True,
    "screen_fps": 12,
    "screen_byte8": 0x64,
    "swap_rb": False,
    "strip_bar": "cue",          # barres LED des touchstrips : "cue" (progression) ou "off"
    "idle": True,                # animation de veille
    "idle_delay": 180,           # secondes sans activité avant la veille
    "idle_speed": 90,            # vitesse de marche (pixels / s)
    "idle_height": 150,          # hauteur du personnage (pixels)
    "idle_bg": "dim",
    "idle_pause_prob": 75,       # % de traversées avec un arrêt (attitude au hasard)            # "dim" (interface assombrie) ou "black"
    "idle_folder": "sprites",
    "idle_wake_swallow": True,   # le contact qui réveille n'envoie rien à l'Eos
    "splash": True,              # écran d'accueil à la connexion du S8
    "splash_file": "splash.gif",
    "splash_hold": 2.0,          # secondes sur la dernière image
    "mappings": None,
}


# ---------------------------------------------------------------------------
# Pont
# ---------------------------------------------------------------------------

class Bridge:
    def __init__(self, cfg_path, sim=False):
        self.cfg_path = cfg_path
        self.sim = sim
        self.lock = threading.RLock()
        self.cfg = copy.deepcopy(DEFAULT_CONFIG)
        self.load()
        self.dev = hw.S8Device(log=self.add_log)
        self.decoder = hw.InputDecoder()
        self.leds = hw.LedState()
        self.osc = None
        self.osc_server = None
        self.log, self.log_id = [], 0
        self._warned = {}
        self.learn_id = None
        self.shift = 0
        self.held = {}                    # control → mappings utilisés à l'appui
        self.state = {}                   # control → dernière valeur (0..1 / 0|1)
        self.virt = {}                    # mapping id → position virtuelle (knobs sans fin)
        self.sent = {}                    # mapping id → dernière valeur envoyée (0..1)
        self.flash = {}
        self.toggles = {}                 # mapping id → état bascule (LED « toggle »)
        self.led_view = {}                # contrôle physique → [niveau, couleur] (façade web)
        self.last_touch = ("", 0.0)       # dernier contrôle manipulé (sélection auto sur la façade)
        self.eos = {"last_pong": 0, "cmdline": "", "chan": "", "cue_active": "", "cue_pending": "",
                    "cue_pct": None, "show": "", "wheels": {}, "fader_names": {}}
        self.toast = ("", 0)
        self.prev_pairs = [None, None]
        self.last_sent = [0.0, 0.0]
        self.frames = [None, None]        # dernières images (aperçu web)
        self.s8_wanted = False
        self.splash_frames = []
        self.splash_start = None
        self.last_activity = time.time()
        self.idle_on = False
        self.idle_forced = False
        self.idle_walk = None             # {"t0", "dir"} traversée en cours
        self.idle_next = 0.0
        self.swallowed = set()
        self.sprites = {"walk": ([], []), "pauses": []}
        self.sprites_h = 0
        self.load_sprites()
        self.add_log(f"S8 → EOS version {VERSION}")
        self.load_splash()
        self.running = True
        for fn in (self._pinger, self._hid_loop, self._out_loop):
            threading.Thread(target=fn, daemon=True).start()

    # ---- persistance / journal ----
    def load(self):
        if os.path.exists(self.cfg_path):
            try:
                with open(self.cfg_path, encoding="utf-8") as f:
                    self.cfg.update(json.load(f))
            except Exception as e:
                print("Config illisible, valeurs par défaut :", e)
        if not self.cfg.get("mappings"):
            self.cfg["mappings"] = default_mappings()

    def save(self):
        with self.lock:
            tmp = self.cfg_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, indent=2, ensure_ascii=False)
            os.replace(tmp, self.cfg_path)

    def add_log(self, txt):
        with self.lock:
            if txt.startswith("⚠"):                      # avertissements : une fois par 30 s
                now = time.time()
                if now - self._warned.get(txt, 0) < 30:
                    return
                self._warned[txt] = now
            self.log_id += 1
            self.log.append((self.log_id, time.strftime("%H:%M:%S ") + txt))
            self.log = self.log[-300:]

    # ---- écran d'accueil ----
    def load_splash(self):
        f = self.cfg.get("splash_file") or "splash.gif"
        path = f if os.path.isabs(f) else os.path.join(HERE, f)
        if not os.path.exists(path):
            self.splash_frames = []
            self.add_log(f"⚠ Accueil : fichier introuvable ({path})")
            return
        try:
            self.splash_frames = screens.load_splash(path, float(self.cfg.get("splash_hold", 2.0)), strict=True)
            self.add_log(f"Accueil : {os.path.basename(path)} chargé ({len(self.splash_frames)} images)")
        except Exception as e:
            self.splash_frames = []
            self.add_log(f"⚠ Accueil : lecture de {os.path.basename(path)} impossible : {e}")

    def play_splash(self):
        if self.splash_frames:
            self.splash_start = time.time()
            self.add_log("Accueil : lecture" + ("" if self.dev.usbdev else " (aperçu seulement : écrans S8 non connectés)"))

    def splash_frame(self, t):
        """Image d'accueil à afficher à l'instant t, ou None si terminé."""
        if self.splash_start is None or not self.splash_frames:
            return None
        el = t - self.splash_start
        for img, dur in self.splash_frames:
            if el < dur:
                return img
            el -= dur
        self.splash_start = None
        return None

    # ---- veille ----
    def load_sprites(self):
        f = self.cfg.get("idle_folder") or "sprites"
        folder = f if os.path.isabs(f) else os.path.join(HERE, f)
        self.sprites_h = int(self.cfg.get("idle_height", 150))
        self.sprites = screens.load_sprites(folder, height=self.sprites_h)
        if self.sprites["walk"][0]:
            pz = ", ".join(f"{p['name']} ({len(p['frames'][0])})" for p in self.sprites["pauses"]) or "aucune"
            self.add_log(f"Veille : marche {len(self.sprites['walk'][0])} images, attitudes : {pz}")
        else:
            self.add_log(f"⚠ Veille : aucune image marche_*.png dans {folder}")

    def activity(self):
        self.last_activity = time.time()

    def idle_frames(self, t, model):
        """Images des deux écrans en veille, ou None si pas en veille."""
        if not self.sprites["walk"][0] or not (self.cfg.get("idle", True) or self.idle_forced):
            self.idle_on = False
            return None
        fading = self.eos["cue_pct"] is not None and self.eos["cue_pct"] < 0.999
        due = self.cfg.get("idle", True) and t - self.last_activity >= float(self.cfg.get("idle_delay", 180))
        if not (due or self.idle_forced) or (fading and not self.idle_forced) or self.splash_start is not None:
            if self.idle_on:
                self.idle_on = False
                self.idle_walk = None
            return None
        if not self.idle_on:
            self.idle_on = True
            self.idle_walk = self.new_walk(t, 1)
            self.add_log("Veille : animation lancée")
        if self.idle_walk is None and t >= self.idle_next:
            self.idle_walk = self.new_walk(t, random.choice((1, -1)))
        base = [screens.render(s, model) for s in (0, 1)]
        base = [screens.dim_image(b, 0.3) if self.cfg.get("idle_bg", "dim") == "dim"
                else screens.Image.new("RGB", (screens.W, screens.H), (0, 0, 0)) for b in base]
        w = self.idle_walk
        if w is None:
            return base
        right, left = self.sprites["walk"]
        frames = right if w["dir"] > 0 else left
        sw = frames[0].width
        speed = float(self.cfg.get("idle_speed", 90))

        def walk_x(dist):
            return -sw + dist if w["dir"] > 0 else 2 * screens.W - dist

        # arrêt en cours : attitude jouée sur place
        if w["pause"] is not None:
            pz = w["pause"]
            pf = pz["anim"]["frames"][0 if w["dir"] > 0 else 1]
            dur = len(pf) / pz["anim"]["fps"] + pz["anim"]["hold"]
            el = t - pz["start"]
            if el < dur:
                img = pf[min(int(el * pz["anim"]["fps"]), len(pf) - 1)]
                x = walk_x(w["pause_at"]) + (sw - img.width) / 2      # même axe que la marche
                return screens.compose_walker(base, img, x)
            w["paused"] += dur
            w["pause"] = None
            w["pause_at"] = None
        dist = (t - w["t0"] - w["paused"]) * speed
        if w["pause_at"] is not None and dist >= w["pause_at"] and self.sprites["pauses"]:
            w["pause"] = {"anim": random.choice(self.sprites["pauses"]), "start": t}
            self.add_log(f"Veille : arrêt « {w['pause']['anim']['name']} »")
            return self.idle_frames(t, model)
        total = 2 * screens.W + sw
        if dist > total:                               # traversée terminée → pause aléatoire
            self.idle_walk = None
            self.idle_next = t + random.uniform(3, 9)
            return base
        # une image de marche tous les ~ sw/12 px parcourus (pas cohérent avec la vitesse)
        k = int(dist / max(6.0, sw / 12)) % len(frames)
        return screens.compose_walker(base, frames[k], walk_x(dist))

    def new_walk(self, t, direction):
        """Nouvelle traversée ; décide s'il s'arrêtera, et où (entièrement sur un écran)."""
        w = {"t0": t, "dir": direction, "paused": 0.0, "pause": None, "pause_at": None}
        right = self.sprites["walk"][0]
        if self.sprites["pauses"] and right and random.uniform(0, 100) < float(self.cfg.get("idle_pause_prob", 75)):
            sw = right[0].width
            pw = max(p["frames"][0][0].width for p in self.sprites["pauses"])
            margin = max(sw, pw) / 2 + 12
            scr = random.choice((0, 1))
            lo, hi = scr * screens.W + margin, (scr + 1) * screens.W - margin
            if hi > lo:
                cx = random.uniform(lo, hi)                  # centre du personnage à l'arrêt
                x_left = cx - sw / 2
                w["pause_at"] = x_left + sw if direction > 0 else 2 * screens.W - x_left
        return w

    # ---- S8 ----
    def connect_s8(self):
        self.s8_wanted = True
        self.dev.close()
        self.decoder = hw.InputDecoder()
        if self.dev.open_hid():
            self.leds.dirty = set(self.leds.buf)
            self.refresh_leds()
            for rep in self.leds.take_dirty():          # ordre documenté : 0x80, 0x81, 0x82
                self.dev.write_report(rep)
            if self.cfg.get("screens"):
                self.dev.send_f8(int(self.cfg.get("screen_byte8", 0x64)))
                time.sleep(0.05)
                self.prev_pairs = [None, None]
                if self.dev.open_display() and self.cfg.get("splash", True):
                    self.play_splash()

    def disconnect_s8(self):
        self.s8_wanted = False
        self.dev.close()

    def release_ni(self, give_back=False):
        """Arrête (ou relance) l'agent matériel NI qui garde le S8."""
        names = ["NIHardwareAgent", "NIHostIntegrationAgent"]
        try:
            if sys.platform == "darwin":
                if give_back:
                    self.dev.close()
                    self.s8_wanted = False
                    for p in ("/Library/Application Support/Native Instruments/Hardware/NIHardwareAgent.app",):
                        subprocess.run(["open", "-g", p], timeout=5)
                else:
                    for n in names:
                        subprocess.run(["pkill", "-9", "-f", n], timeout=5)
            elif sys.platform.startswith("win"):
                if give_back:
                    self.dev.close()
                    self.s8_wanted = False
                    p = r"C:\Program Files\Common Files\Native Instruments\Hardware\NIHardwareAgent.exe"
                    if os.path.exists(p):
                        subprocess.Popen([p])
                else:
                    for n in names:
                        subprocess.run(["taskkill", "/F", "/IM", n + ".exe"], timeout=5,
                                       capture_output=True)
            else:
                self.add_log("Linux : rien à arrêter (vérifie les droits udev sur le S8)")
                return
            self.add_log("Agent NI relancé" if give_back else "Agent NI arrêté")
        except Exception as e:
            self.add_log(f"⚠ Agent NI : {e}")

    def _hid_loop(self):
        last_try = 0
        while self.running:
            if not self.dev.hid:
                if self.s8_wanted and time.time() - last_try > 3:
                    last_try = time.time()
                    self.connect_s8()
                time.sleep(0.1)
                continue
            data = self.dev.read(50)
            if data:
                for ev in self.decoder.feed(data):
                    self.on_event(*ev)

    def _out_loop(self):
        last_frame = 0
        while self.running:
            t = time.time()
            self.refresh_leds()
            for rep in self.leds.take_dirty():
                self.dev.write_report(rep)
            fps = max(1, int(self.cfg.get("screen_fps", 12)))
            splash = self.splash_frame(t)
            if splash is not None or self.idle_on:
                fps = max(fps, 20)
            if t - last_frame >= 1.0 / fps:
                last_frame = t
                model = None if splash is not None else self.screen_model()
                idle = None if splash is not None else self.idle_frames(t, model)
                for s in (0, 1):
                    img = splash if splash is not None else (idle[s] if idle else screens.render(s, model))
                    self.frames[s] = img
                    if self.dev.usbdev and self.cfg.get("screens"):
                        pairs = hw.rgb_to_pairs(img, self.cfg.get("swap_rb", False))
                        prev = self.prev_pairs[s]
                        if prev is not None and t - self.last_sent[s] < 1.0 and np.array_equal(prev, pairs):
                            continue
                        frame = hw.encode_frame(s, pairs, prev)
                        if self.dev.write_frame(frame):
                            self.prev_pairs[s] = pairs
                            self.last_sent[s] = t
                        else:
                            self.prev_pairs = [None, None]
            time.sleep(0.02)

    # ---- LED ----
    LED_MODES = {"press": "Faible, fort à l'appui", "on": "Toujours allumée", "off": "Éteinte",
                 "go": "Clignote pendant un fondu", "shift": "Allumée quand SHIFT est tenu",
                 "toggle": "Bascule à chaque appui"}

    @staticmethod
    def led_mode(m):
        mode = m.get("led_mode")
        if not mode:
            mode = "press" if m.get("led", True) else "off"
            if m.get("action") == "key" and m.get("target") == "go_0" and mode == "press":
                mode = "go"
            if m.get("action") == "shift" and mode == "press":
                mode = "shift"
        return mode

    def refresh_leds(self):
        with self.lock:
            maps = list(self.cfg["mappings"])
        now = time.time()
        pct = self.eos["cue_pct"]
        fading = pct is not None and pct < 0.999
        layer = "shift" if self.shift else "normal"
        chosen = {}                                    # source → mapping qui pilote la LED
        for m in maps:
            src = m.get("src")
            if not src:
                continue
            cur = chosen.get(src)
            if cur is None or (m.get("layer", "normal") == layer and cur.get("layer", "normal") != layer):
                chosen[src] = m
        view = {}
        # les touches passent en dernier : elles l'emportent sur « toucher » pour une LED partagée
        order = sorted(chosen.items(), key=lambda kv: hw.CONTROLS.get(kv[0], {}).get("kind") in ("button", "pad"))
        for src, m in order:
            kind = hw.CONTROLS.get(src, {}).get("kind")
            mode = self.led_mode(m)
            pressed = self.state.get(src, 0) == 1 and kind in ("button", "pad")
            if mode == "off":
                level = "off"
            elif mode == "on":
                level = "on"
            elif mode == "shift":
                level = "on" if self.shift else "off"
            elif mode == "toggle":
                level = "on" if self.toggles.get(m["id"]) else "dim"
            elif mode == "go":
                level = "on" if pressed or (fading and int(now * 4) % 2) else "dim"
            else:
                level = "on" if pressed else "dim"
            if m.get("led_addr"):
                self.leds.set_addr(m["led_addr"], level)
            else:
                self.leds.set_control(src, level, m.get("color"))
            phys = hw.INPUT_TO_PHYS.get(src, src)
            view[phys] = [level, m.get("color") if hw.LEDS.get(src, {}).get("type") == "rgb" else None]
        # barres des touchstrips : valeur de l'assignation, sinon progression du cue
        for side, S in (("left", "Left"), ("right", "Right")):
            sid = f"TstTouchstrip{S}"
            m = next((x for x in maps if x.get("src") == sid and x["action"] in CONT), None)
            if m is not None:
                frac = self.sent.get(m["id"]) or 0.0
            elif self.cfg.get("strip_bar", "cue") == "cue" and pct is not None:
                frac = pct
            else:
                frac = 0.0
            self.leds.set_bar(sid, frac)
            view[f"{side}.touchstrip"] = ["bar", round(frac, 3)]
        ok = time.time() - self.eos["last_pong"] < 5
        for side, rep in (("left", 0x80), ("right", 0x81)):
            self.leds.set_raw(rep, 54, self.leds.ON if ok else self.leds.OFF)            # DECK blanc = Eos
            self.leds.set_raw(rep, 55, self.leds.ON if self.shift else self.leds.OFF)    # DECK bleu = SHIFT
            view[f"{side}.deck_switch"] = ["on" if (ok or self.shift) else "off", "BLUE" if self.shift else None]
        self.led_view = view

    # ---- OSC ----
    def connect_osc(self):
        self.disconnect_osc()
        c = self.cfg
        self.osc = SimpleUDPClient(c["eos_ip"], int(c["eos_port"]))
        disp = Dispatcher()
        disp.set_default_handler(self._on_osc)
        try:
            self.osc_server = ThreadingOSCUDPServer(("0.0.0.0", int(c["local_port"])), disp)
            threading.Thread(target=self.osc_server.serve_forever, daemon=True).start()
        except OSError as e:
            self.add_log(f"⚠ Port de réception {c['local_port']} indisponible : {e}")
        self.add_log(f"OSC → {c['eos_ip']}:{c['eos_port']}  (retours sur :{c['local_port']})")
        self.send("/eos/user", int(c["eos_user"]))
        if any(m["action"] in ("fader", "fire") for m in c["mappings"]):
            self.send(f"/eos/fader/1/config/{int(c['fader_count'])}")
        self.send("/eos/reset")
        self.send("/eos/ping")

    def disconnect_osc(self):
        if self.osc_server:
            try:
                self.osc_server.shutdown()
                self.osc_server.server_close()
            except Exception:
                pass
        self.osc_server = None
        self.osc = None
        self.eos["last_pong"] = 0

    def _on_osc(self, addr, *args):
        e = self.eos
        a0 = args[0] if args else None
        u = int(self.cfg["eos_user"])
        if addr.startswith("/eos/out/ping"):
            e["last_pong"] = time.time()
        elif addr == f"/eos/out/user/{u}/cmd" or (u == -1 and addr == "/eos/out/cmd"):
            if str(a0 or "") != e["cmdline"]:
                self.activity()
            e["cmdline"] = str(a0 or "")
        elif addr == "/eos/out/active/chan":
            e["chan"] = str(a0 or "")
            e["wheels"] = {}
        elif addr == "/eos/out/active/cue/text":
            if str(a0 or "") != e["cue_active"]:
                self.activity()
            e["cue_active"] = str(a0 or "")
        elif addr == "/eos/out/pending/cue/text":
            e["cue_pending"] = str(a0 or "")
        elif addr.startswith("/eos/out/active/cue") and isinstance(a0, (int, float)):
            v = float(a0)
            e["cue_pct"] = v / 100.0 if v > 1.0 else v
        elif addr.startswith("/eos/out/active/wheel/"):
            try:
                n = int(addr.rsplit("/", 1)[1])
                if a0:
                    e["wheels"][n] = str(a0)
                else:
                    e["wheels"].pop(n, None)
            except ValueError:
                pass
        elif addr == "/eos/out/show/name":
            e["show"] = str(a0 or "")
        elif addr.startswith("/eos/out/fader/1/") and addr.endswith("/name"):
            try:
                e["fader_names"][int(addr.split("/")[5])] = str(a0 or "")
            except (ValueError, IndexError):
                pass

    def _pinger(self):
        while self.running:
            if self.osc:
                try:
                    self.osc.send_message("/eos/ping", [])
                except Exception:
                    pass
            time.sleep(2)

    def send(self, addr, *args, quiet=False):
        if self.sim and not self.osc:
            if not quiet:
                self.add_log(f"(sim) → {addr} {' '.join(map(str, args))}")
            return
        if not self.osc:
            return
        try:
            self.osc.send_message(addr, list(args))
            if not quiet:
                self.add_log(f"→ {addr} {' '.join(map(str, args))}")
        except Exception as ex:
            self.add_log(f"⚠ envoi {addr} : {ex}")

    # ---- événements S8 ----
    def on_event(self, cid, kind, val):
        c = hw.CONTROLS.get(cid, {})
        is_press = kind in ("button", "pad") and val
        # réveil : le contact qui sort de veille n'envoie rien à l'Eos
        if self.idle_on or self.idle_forced:
            self.idle_forced = False
            self.idle_on = False
            self.idle_walk = None
            self.activity()
            self.add_log("Veille : réveil")
            if self.cfg.get("idle_wake_swallow", True) and kind != "touch":
                if is_press:
                    self.swallowed.add(cid)
                if kind in ("button", "pad"):
                    self.state[cid] = val
                return
        if kind in ("button", "pad") and not val and cid in self.swallowed:
            self.swallowed.discard(cid)
            self.state[cid] = 0
            return
        if kind != "touch":
            self.activity()
        if kind in ("button", "pad", "touch"):
            self.state[cid] = val
            if val:
                self.add_log(f"S8 {c.get('label', cid)}")
                if kind != "touch":
                    self.last_touch = (cid, time.time())
        elif kind == "analog":
            old = self.state.get(cid)
            self.state[cid] = val
            if old is not None and abs(val - old) > 0.03:
                self.last_touch = (cid, time.time())
        else:
            self.add_log(f"S8 {c.get('label', cid)} {val:+d}")
            self.last_touch = (cid, time.time())

        with self.lock:
            if self.learn_id:
                if kind in ("button", "pad"):
                    big = val == 1
                elif kind == "touch":
                    big = False          # le toucher précède toujours le mouvement : on l'ignore
                elif kind == "encoder":
                    big = True
                else:
                    big = self._learn_analog(cid, val)
                if big:
                    for m in self.cfg["mappings"]:
                        if m["id"] == self.learn_id:
                            m["src"] = cid
                            self.add_log(f"✔ « {m['label']} » ← {c.get('label', cid)}")
                    self.learn_id = None
                    self.save()
                return
            cands = [m for m in self.cfg["mappings"] if m.get("src") == cid]
        if not cands:
            return

        is_btn = kind in ("button", "pad", "touch")
        if is_btn and not val and cid in self.held:
            targets = self.held.pop(cid)
        else:
            layer = "shift" if self.shift > 0 else "normal"
            targets = [m for m in cands if m["action"] == "shift" or m.get("layer", "normal") == layer]
            if not targets and layer == "shift":
                targets = [m for m in cands if m.get("layer", "normal") == "normal"]
            if is_btn and val:
                self.held[cid] = targets
        for m in targets:
            self.flash[m["id"]] = time.time()
            if is_btn and val and self.led_mode(m) == "toggle":
                self.toggles[m["id"]] = not self.toggles.get(m["id"])
            try:
                self.run_action(m, cid, kind, val)
            except Exception as ex:
                self.add_log(f"⚠ {m['label']} : {ex}")

    _learn_ref = {}

    def _learn_analog(self, cid, val):
        """En apprentissage, un fader/knob doit bouger d'au moins 8 % pour être retenu."""
        ref = self._learn_ref.setdefault((self.learn_id, cid), val)
        return abs(val - ref) > 0.08

    def _analog_delta(self, cid, val, m):
        key = ("abs", m["id"])
        last = self.virt.get(key)
        self.virt[key] = val
        if last is None:
            return 0.0
        d = val - last
        if d > 0.5:
            d -= 1.0
        elif d < -0.5:
            d += 1.0
        return d

    def run_action(self, m, cid, kind, val):
        a, t = m["action"], str(m.get("target", "")).strip()
        lo, hi = float(m.get("min", 0)), float(m.get("max", 1))
        is_btn = kind in ("button", "pad", "touch")
        pressed = bool(val) if is_btn else True

        if a == "shift":
            if is_btn:
                self.shift = max(0, self.shift + (1 if val else -1))
            return
        if a == "key":
            if is_btn:
                self.send(f"/eos/key/{t}", 1.0 if val else 0.0)
                if val:
                    self.set_toast(f"{m['label']}")
            elif kind == "encoder":
                for _ in range(min(abs(int(val)), 10)):
                    self.send(f"/eos/key/{t}", 1.0, quiet=True)
                    self.send(f"/eos/key/{t}", 0.0, quiet=True)
            return
        if a == "fire":
            if is_btn:
                self.send(f"/eos/fader/{t}/fire", 1.0 if val else 0.0)
            return
        if a in ("cmd", "newcmd"):
            if pressed and (not is_btn or val):
                self.send(f"/eos/{a}", t)
                self.set_toast(t)
            return
        if a == "wheel":
            scale = float(m.get("scale", 1))
            if is_btn:
                ticks = scale if val else 0
            elif kind == "encoder":
                ticks = val * scale
            else:
                ticks = self._analog_delta(cid, val, m) * scale
            if ticks:
                self.send(f"/eos/wheel/{t}", float(round(ticks, 3)), quiet=True)
                self.sent[m["id"]] = None
                self.set_toast(f"{m['label']} {'+' if ticks > 0 else ''}{ticks:.1f}")
            return
        if a in CONT:
            if is_btn:
                v = 1.0 if val else 0.0
            elif kind == "encoder":
                v = min(1.0, max(0.0, self.sent.get(m["id"]) or 0.0) + val * 0.01 * float(m.get("scale", 1)))
            elif cid.startswith("End"):     # knob sans fin → position virtuelle
                v = min(1.0, max(0.0, (self.sent.get(m["id"]) or 0.0) + self._analog_delta(cid, val, m)))
            else:
                v = val
            self.sent[m["id"]] = v
            out = lo + (hi - lo) * v
            addr = {"fader": f"/eos/fader/{t}", "sub": f"/eos/sub/{t}",
                    "param": f"/eos/param/{t}", "osc": t}[a]
            if a == "osc" and is_btn:
                self.send(addr, out)
            else:
                self.send(addr, round(out, 4), quiet=True)
            self.set_toast(f"{m['label']}  {v*100:.0f} %")

    def set_toast(self, txt):
        self.toast = (txt, time.time())

    def test_mapping(self, mid):
        with self.lock:
            m = next((x for x in self.cfg["mappings"] if x["id"] == mid), None)
        if not m:
            return
        cid = m.get("src") or "test"
        if m["action"] in CONT:
            self.run_action(m, cid, "analog_test", 1.0)
            time.sleep(0.4)
            self.run_action(m, cid, "analog_test", 0.0)
        elif m["action"] == "wheel":
            self.run_action(m, cid, "encoder", 1)
        else:
            self.run_action(m, cid, "button", 1)
            time.sleep(0.15)
            self.run_action(m, cid, "button", 0)

    # ---- modèle d'écran ----
    def screen_model(self):
        e = self.eos
        now = time.time()
        layer = "shift" if self.shift else "normal"
        with self.lock:
            maps = list(self.cfg["mappings"])
        by_src = {}
        for m in maps:
            if not m.get("src") or m["action"] == "shift":
                continue
            cur = by_src.get(m["src"])
            if cur is None or (m.get("layer", "normal") == layer and cur.get("layer", "normal") != layer):
                by_src[m["src"]] = m

        def cell(cid, touch_id):
            m = by_src.get(cid)
            if not m:
                return {}
            touched = self.state.get(touch_id) == 1
            if m["action"] == "wheel":
                return {"label": m["label"], "text": f"roue {m['target']}", "value": None, "touched": touched}
            v = self.sent.get(m["id"])
            txt = ""
            if m["action"] == "fader":
                try:
                    n = int(str(m["target"]).split("/")[1])
                    txt = e["fader_names"].get(n, "")
                except (IndexError, ValueError):
                    pass
            if v is not None:
                txt = (txt + "  " if txt else "") + f"{v*100:.0f} %"
            return {"label": m["label"], "text": txt or ACTIONS[m["action"]].split(" (")[0],
                    "value": v, "touched": touched}

        cells = {}
        for side, S in (("left", "Left"), ("right", "Right")):
            cells[side] = [cell(f"EndKnob{i}{S}", f"CapKnob{i}{S}") for i in range(1, 5)] + \
                          [cell(f"FadFader{i}{S}", f"CapFader{i}{S}") for i in range(1, 5)]
        return {
            "eos_ok": now - e["last_pong"] < 5,
            "user": self.cfg.get("eos_user"),
            "shift": self.shift > 0,
            "cmdline": e["cmdline"], "chan": e["chan"],
            "cue_active": e["cue_active"], "cue_pending": e["cue_pending"], "cue_pct": e["cue_pct"],
            "show": e["show"],
            "wheels": [e["wheels"][k] for k in sorted(e["wheels"])],
            "toast": self.toast, "cells": cells,
        }

    def state_json(self, since):
        with self.lock:
            now = time.time()
            return {
                "cfg": self.cfg, "actions": ACTIONS,
                "controls": [{"id": c["id"], "label": c["label"], "group": c["group"], "kind": c["kind"],
                              "led": c["id"] in hw.LEDS} for c in hw.SPEC["controls"]],
                "palette": list(hw.PALETTE),
                "hid_ok": self.dev.hid is not None, "disp_ok": self.dev.usbdev is not None,
                "libs": {"hid": hw.hid is not None, "usb": hw.usb is not None},
                "osc_on": self.osc is not None,
                "eos_ok": now - self.eos["last_pong"] < 5,
                "cmdline": self.eos["cmdline"], "learn": self.learn_id, "shift": self.shift > 0,
                "active": [i for i, ts in self.flash.items() if now - ts < 0.3],
                "pressed": [k for k, v in self.state.items() if v == 1],
                "log": [l for l in self.log if l[0] > since],
                "local_ips": local_ips(), "platform": sys.platform, "sim": self.sim,
                "version": VERSION,
                "values": {k: round(v, 3) for k, v in self.state.items()
                           if hw.CONTROLS.get(k, {}).get("kind") in ("analog", "strip")},
                "ledview": self.led_view,
                "last_touch": [self.last_touch[0], round(now - self.last_touch[1], 2)] if self.last_touch[0] else None,
                "led_modes": self.LED_MODES,
                "idle_on": self.idle_on, "idle_in": max(0, round(float(self.cfg.get("idle_delay", 180)) - (now - self.last_activity))),
            }


def local_ips():
    ips = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except Exception:
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ips.add(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    return sorted(i for i in ips if not i.startswith("127."))


# ---------------------------------------------------------------------------
# Serveur web
# ---------------------------------------------------------------------------

def make_handler(b):
    class Hd(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, body, ctype, code=200, extra=None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code=200):
            self._send(json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8", code)

        def do_GET(self):
            p = self.path.split("?")[0]
            if p in ("/", "/index.html"):
                with open(os.path.join(HERE, "interface.html"), "rb") as f:
                    self._send(f.read(), "text/html; charset=utf-8")
            elif p == "/api/state":
                since = 0
                if "since=" in self.path:
                    try:
                        since = int(self.path.split("since=")[1].split("&")[0])
                    except ValueError:
                        pass
                self._json(b.state_json(since))
            elif p.startswith("/api/screen/"):
                s = 1 if p.endswith("1.png") else 0
                img = b.frames[s] or screens.render(s, b.screen_model())
                buf = io.BytesIO()
                img.save(buf, "PNG")
                self._send(buf.getvalue(), "image/png")
            elif p == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
            elif p == "/api/layout":
                self._json({"layout": hw.LAYOUT, "inputs": {c["id"]: c for c in hw.SPEC["controls"]},
                            "leds": {k: v["type"] for k, v in hw.LEDS.items()}, "palette": list(hw.PALETTE),
                            "palette_bytes": hw.PALETTE})
            elif p == "/api/export":
                body = json.dumps(b.cfg["mappings"], indent=2, ensure_ascii=False).encode()
                self._send(body, "application/json",
                           extra={"Content-Disposition": 'attachment; filename="mapping_s8_eos.json"'})
            else:
                self._json({"err": "404"}, 404)

        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except Exception:
                body = {}
            p = self.path
            if p == "/api/config":
                with b.lock:
                    for k in ("eos_ip",):
                        if k in body:
                            b.cfg[k] = str(body[k])
                    for k in ("eos_port", "local_port", "eos_user", "fader_count", "screen_fps", "screen_byte8",
                              "idle_delay", "idle_speed", "idle_height", "idle_pause_prob"):
                        if k in body:
                            b.cfg[k] = int(body[k])
                    if "idle_bg" in body:
                        b.cfg["idle_bg"] = "black" if body["idle_bg"] == "black" else "dim"
                    reload_sprites = "idle_height" in body and int(body["idle_height"]) != b.sprites_h
                    for k in ("screens", "swap_rb", "splash", "idle", "idle_wake_swallow"):
                        if k in body:
                            b.cfg[k] = bool(body[k])
                b.save()
                b.prev_pairs = [None, None]
                if reload_sprites:
                    b.load_sprites()
            elif p == "/api/connect_eos":
                b.connect_osc()
            elif p == "/api/disconnect_eos":
                b.disconnect_osc()
                b.add_log("Eos déconnectée")
            elif p == "/api/connect_s8":
                threading.Thread(target=b.connect_s8, daemon=True).start()
            elif p == "/api/disconnect_s8":
                b.disconnect_s8()
                b.add_log("S8 libéré")
            elif p == "/api/release_ni":
                b.release_ni(give_back=bool(body.get("give_back")))
            elif p == "/api/idle_test":
                b.load_sprites()
                b.idle_forced = True
                b.idle_on = False
            elif p == "/api/idle_stop":
                b.idle_forced = False
                b.idle_on = False
                b.idle_walk = None
                b.activity()
            elif p == "/api/splash":
                b.load_splash()
                b.play_splash()
            elif p == "/api/screen_init":
                b.dev.send_f8(int(b.cfg.get("screen_byte8", 0x64)))
                b.prev_pairs = [None, None]
            elif p == "/api/mappings":
                with b.lock:
                    b.cfg["mappings"] = body.get("mappings", [])
                b.save()
            elif p == "/api/learn":
                with b.lock:
                    b.learn_id = None if b.learn_id == body.get("id") else body.get("id")
                    b._learn_ref = {}
            elif p == "/api/test":
                threading.Thread(target=b.test_mapping, args=(body.get("id"),), daemon=True).start()
            elif p == "/api/reset":
                with b.lock:
                    b.cfg["mappings"] = default_mappings()
                b.save()
            elif p == "/api/ledprobe":
                try:
                    b.leds.set_raw(int(str(body["report"]), 16), int(body["offset"]), int(body["value"]))
                except Exception as ex:
                    b.add_log(f"⚠ sonde LED : {ex}")
            elif p == "/api/sim":
                b.on_event(body["id"], body["kind"], body["value"])
            elif p == "/api/raw":
                b.send(body.get("addr", "/eos/ping"), *body.get("args", []))
            self._json({"ok": True})
    return Hd


def main():
    ap = argparse.ArgumentParser(description="Pont Traktor Kontrol S8 (HID + écrans) → ETC Eos (OSC)")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--config", default=os.path.join(HERE, "s8_eos_config.json"))
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--sim", action="store_true", help="sans S8 : commandes simulées depuis l'interface")
    args = ap.parse_args()

    bridge = Bridge(args.config, sim=args.sim)
    bridge.save()
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(bridge))
    url = f"http://localhost:{args.port}"
    print(f"S8 → EOS v{VERSION} prêt : {url}   (Ctrl+C pour quitter)")
    bridge.play_splash()            # visible aussi dans l'aperçu web
    if not args.sim:
        bridge.connect_s8()
    bridge.connect_osc()
    if not args.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        bridge.running = False
        bridge.disconnect_osc()
        for r in (0x80, 0x81, 0x82):                 # éteint les LED en sortant
            if bridge.dev.hid:
                bridge.dev.write_report(bytes([r] + [0] * (hw.LedState.LEN[r] - 1)))
        bridge.dev.close()


if __name__ == "__main__":
    main()
