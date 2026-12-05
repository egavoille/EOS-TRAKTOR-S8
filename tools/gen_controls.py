"""Génère s8_controls.json à partir des tables CC BY 4.0 de kontrol-s8-protocol."""
import csv, json, re, sys
src = sys.argv[1]; out = sys.argv[2]
rows = list(csv.DictReader(open(f"{src}/data/HID_INPUT.csv", encoding="utf-8")))

SIDE = {"Left": "gauche", "Right": "droite"}
NAMES = {
 "BackButton": "Back", "CaptureButton": "Capture", "CueButton": "Cue", "EditButton": "Edit",
 "FluxButton": "Flux", "HotcueButton": "Hotcue", "LoopButton": "Loop", "PlayButton": "Play",
 "RemixButton": "Remix", "SelectButton": "Select", "ShiftButton": "SHIFT", "SliceButton": "Slice/Freeze",
 "SyncButton": "Sync", "BrowseKnob": "Browse", "LoopKnob": "Encodeur Loop", "Touchstrip": "Touchstrip",
}
def label(cid, phys):
    m = re.match(r"(Btn|Cap|Enc|End|Fad|Knb|Xfd)(.*?)(Left|Right|Mixer)?$", cid)
    if cid.startswith("DISPLAY_"):
        s = "gauche" if "LEFT" in cid else "droite"
        return f"Bouton écran {s} {int(cid[-2:])}"
    if cid.startswith("PHYSICAL_DECK"):
        return "Deck " + ("gauche" if "LEFT" in cid else "droite")
    if not m:
        return phys
    pre, core, side = m.groups()
    s = SIDE.get(side, "")
    mm = re.match(r"(Pad|OnButton|Fx|Knob|Fader)(\d)(Button|Knob)?$", core)
    if pre == "Btn" and core.startswith("Fxass"):
        return f"FX assign {core[5]} {core[6]}"
    if pre == "Btn" and core in ("PflA","PflB","PflC","PflD"):
        return f"Cue casque {core[-1]}"
    if core in ("Snap", "Quantize", "Tempo") and side == "Mixer":
        return {"Snap":"Snap","Quantize":"Quantize","Tempo":"Tempo"}[core] + (" (encodeur)" if pre=="Enc" else "")
    if pre == "End":
        return f"Knob {core[-1]} {s} (sous écran)"
    if pre == "Fad" and core.startswith("Fader"):
        return f"Fader {core[-1]} {s} (sous écran)"
    if pre == "Fad" and core.startswith("Linefader"):
        return f"Line fader {core[-1]}"
    if pre == "Xfd":
        return "Crossfader"
    if pre == "Knb" and side == "Mixer":
        k = re.match(r"(Filter|Gain|Hi|Mid|Low)([ABCD])", core)
        return {"Filter":"Filtre","Gain":"Gain","Hi":"EQ Hi","Mid":"EQ Mid","Low":"EQ Low"}[k.group(1)] + " " + k.group(2)
    if pre == "Knb" and core.startswith("Fx"):
        return f"Knob FX {core[2]} {s}"
    if pre == "Cap":
        if mm:
            base = {"Knob":"Knob","Fader":"Fader","Fx":"Knob FX"}[mm.group(1)]
            return f"Toucher {base} {mm.group(2)} {s}"
        return f"Toucher {NAMES.get(core, core)} {s}"
    if mm:
        base = {"Pad":"Pad","OnButton":"On","Fx":"FX"}[mm.group(1)]
        return f"{base} {mm.group(2)} {s}"
    if pre == "Enc":
        return f"{NAMES.get(core, core)} {s} (rotation)"
    n = NAMES.get(core, core)
    if core in ("BrowseKnob", "LoopKnob"):
        n += " (appui)"
    return f"{n} {s}".strip()

def group(cid, side):
    if "Mixer" in cid or cid.startswith("Xfd"): return "Mixer"
    if side in ("LEFT",) or "Left" in cid or "LEFT" in cid: return "Gauche"
    if side in ("RIGHT",) or "Right" in cid or "RIGHT" in cid: return "Droite"
    return "Mixer"

controls = []
for r in rows:
    if not r["byte_offset_with_report_id"]:
        continue  # touchstrip position non résolue
    st = r["signal_type"]
    c = {"id": r["control_id"], "label": label(r["control_id"], r["physical_label"]),
         "group": group(r["control_id"], r["side_channel"]),
         "report": int(r["report_id"]), "offset": int(r["byte_offset_with_report_id"])}
    if st in ("BUTTON", "PUSH", "TOUCH"):
        c["kind"] = "touch" if st == "TOUCH" else ("pad" if r["physical_component_type"] == "PAD" else "button")
        c["mask"] = int(r["bit_mask"])
    elif st == "ANALOG":
        c["kind"] = "analog"
        w = int(r["field_width"])
        if w == 1:  # seul l'octet haut d'un champ 12 bits LE a été relevé
            c["offset"] -= 1
            c["note"] = "largeur 2 déduite (octet haut observé seul)"
        c["width"] = 2
    elif st == "ENCODER_RELATIVE":
        c["kind"] = "encoder"
        if r["modulus"]:
            c["mask"] = int(r["bit_mask"]); c["shift"] = int(r["shift"] or 0); c["mod"] = int(r["modulus"])
            c["sign"] = -1 if r["direction"] == "CW_DECREASES" else 1
        else:
            c["mask"] = 255; c["shift"] = 0; c["mod"] = 256; c["sign"] = 1
    else:
        continue
    controls.append(c)

# Entrées présentes seulement dans l'Atlas (boutons Filter du mixer, position des touchstrips)
import re as _re
_h = open(f"{src}/atlas/Kontrol-S8-Hardware-Protocol-Atlas-v1.00.html", encoding="utf-8").read()
def _atlas_input(k):
    i = _h.find(f'"{k}":{{'); j = _h.find("}", i)
    return json.loads(_h[i + len(k) + 3:j + 1])
for k, lab in [("BtnMixerFilterAMixer", "Bouton Filter A"), ("BtnMixerFilterBMixer", "Bouton Filter B"),
               ("BtnMixerFilterCMixer", "Bouton Filter C"), ("BtnMixerFilterDMixer", "Bouton Filter D")]:
    d = _atlas_input(k)
    controls.append({"id": k, "label": lab, "group": "Mixer", "report": int(d["report_id"]),
                     "offset": int(d["byte_offset_with_report_id"]), "kind": "button", "mask": int(d["bit_mask_hex"], 16)})
for k, side in [("TstTouchstripLeft", "gauche"), ("TstTouchstripRight", "droite")]:
    d = _atlas_input(k)
    controls.append({"id": k, "label": f"Touchstrip {side} (position)", "group": "Gauche" if side == "gauche" else "Droite",
                     "report": int(d["report_id"]), "offset": int(d["byte_offset_with_report_id"]),
                     "kind": "strip", "min": 2, "max": 255})

# LED connues (offset avec Report ID). Gauche = 0x80, droite = 0x81, mixer = 0x82
LED_DECK = {"PlayButton": 60, "CueButton": 59, "SyncButton": 58, "FluxButton": 53, "LoopButton": 48,
            "SliceButton": 50, "RemixButton": 52, "OnButton1": 41, "OnButton2": 42, "OnButton3": 43,
            "OnButton4": 44, "Fx1Button": 26, "Fx2Button": 27, "Fx3Button": 28, "Fx4Button": 29}
leds = {}
for side, rep in (("Left", 0x80), ("Right", 0x81)):
    for k, off in LED_DECK.items():
        leds[f"Btn{k}{side}"] = {"report": rep, "offset": off, "type": "mono"}
    for n in range(1, 9):
        leds[f"BtnPad{n}{side}"] = {"report": rep, "offset": 1 + 3 * (n - 1), "type": "rgb"}
for k, off in {"BtnFxassLAMixer": 47, "BtnFxassRAMixer": 48, "BtnSnapMixer": 49, "BtnQuantizeMixer": 50,
               "BtnFxassLBMixer": 51, "BtnFxassRBMixer": 52}.items():
    leds[k] = {"report": 0x82, "offset": off, "type": "mono"}
extra_leds = {"DECK_WHITE_LEFT": [0x80, 54], "DECK_BLUE_LEFT": [0x80, 55],
              "DECK_WHITE_RIGHT": [0x81, 54], "DECK_BLUE_RIGHT": [0x81, 55]}

palette = {r["name"]: [int(b, 16) for b in r["bytes"].split()]
           for r in csv.DictReader(open(f"{src}/data/PAD_COLOR_PALETTE.csv", encoding="utf-8"))}

ids = {c["id"] for c in controls}
for k in leds: assert k in ids, k
# contrôle de collisions bit
seen = {}
for c in controls:
    if "mask" in c and c["kind"] != "encoder":
        key = (c["report"], c["offset"], c["mask"])
        assert key not in seen, (c["id"], seen.get(key))
        seen[key] = c["id"]

data = {"_source": "Dérivé de kontrol-s8-protocol (gusgustavodj), CC BY 4.0 — https://github.com/gusgustavodj/kontrol-s8-protocol",
        "vid": 0x17CC, "pid": 0x1370, "hid_interface": 5, "display_interface": 6, "display_ep": 0x04,
        "led_report_len": {"128": 119, "129": 119, "130": 74},
        "f8_init": [0xF8, 0xE0, 0x01, 0x10, 0x01, 0x05, 0x60, 0x00, 0x64, 0x32, 0x00],
        "controls": controls, "leds": leds, "extra_leds": extra_leds, "pad_palette": palette}
json.dump(data, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
from collections import Counter
print(len(controls), Counter(c["kind"] for c in controls), len(leds), "LED")
for c in controls[:3]+[x for x in controls if x["kind"]in("analog","encoder")][:4]: print(c)
