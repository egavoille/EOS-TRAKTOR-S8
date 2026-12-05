"""s8_layout.json : contrôles physiques du S8 (Atlas kontrol-s8-protocol, CC BY 4.0) → entrées HID + LED."""
import json, re, sys
from html.parser import HTMLParser
src, out = sys.argv[1], sys.argv[2]
h = open(f"{src}/atlas/Kontrol-S8-Hardware-Protocol-Atlas-v1.00.html", encoding="utf-8").read()
pat = re.compile(r'\{"id":"([a-z0-9_.]+)","label":"([^"]*)","section":"([^"]*)","category":"([^"]*)",'
                 r'"input_ids":\[([^\]]*)\],"output_ids":\[([^\]]*)\]')
atlas = {}
for m in pat.finditer(h):
    i, l, sec, cat, ins, outs = m.groups()
    atlas[i] = dict(long=l, section=sec, category=cat, inputs=json.loads(f"[{ins}]"), outputs=json.loads(f"[{outs}]"))

# noms courts sérigraphiés (aria-label du premier panneau)
short = {}
for m in re.finditer(r'aria-label="([^"]*)" class="part ([^"]*)" data-control="([^"]+)"', h):
    short.setdefault(m.group(3), (m.group(1), m.group(2)))

idx = {r["output_id"]: r for r in json.load(open(f"{src}/data/ATLAS_OUTPUT_STATE_INDEX.json"))}
ctl = json.load(open(sys.argv[3]))
table = {c["id"]: c for c in ctl["controls"]}
ROLE = {"button": "Appui", "pad": "Appui", "touch": "Toucher", "analog": "Position", "encoder": "Rotation", "strip": "Position"}

def led_of(outputs):
    mono, rgb, bar, extra = [], [], [], []
    for o in outputs:
        r = idx[o]
        if r.get("transport") != "HID_OUTPUT_REPORT" or not r["raw_offsets_with_report_id"].strip():
            continue   # LED par feature report (CUE/PFL) : non établies → ignorées
        rep = int(r["report_id"], 16)
        offs = [int(x) for x in r["raw_offsets_with_report_id"].split(";")]
        if len(offs) == 3:
            rgb.append((rep, offs[0], o))
        elif o.startswith("DECK_"):
            extra.append((rep, offs[0], o))
        else:
            mono.append((rep, offs[0], o))
    if rgb:
        rep, o0, oid = rgb[0]
        return {"type": "rgb", "report": rep, "offset": o0, "out": oid}
    if len(mono) > 3:   # touchstrip : barre de LED
        return {"type": "bar", "report": mono[0][0], "offsets": [o for _, o, _ in mono]}
    if mono:
        rep, o0, oid = mono[0]
        return {"type": "mono", "report": rep, "offset": o0, "out": oid}
    if extra:
        return {"type": "deck", "white": [extra[0][0], extra[0][1]], "blue": [extra[1][0], extra[1][1]] if len(extra) > 1 else None}
    return None

controls = {}
for aid, a in atlas.items():
    if aid not in short:
        continue
    name, cls = short[aid]
    ins = [{"id": i, "kind": table[i]["kind"], "role": ROLE[table[i]["kind"]]} for i in a["inputs"] if i in table]
    controls[aid] = {"name": name, "long": a["long"], "part": cls.split()[0], "category": a["category"],
                     "section": a["section"], "inputs": ins, "led": led_of(a["outputs"])}

# comparaison avec l'ancienne table de LED
old = ctl["leds"]
for aid, c in controls.items():
    for i in c["inputs"]:
        if i["id"] in old and c["led"] and c["led"].get("offset") is not None:
            o = old[i["id"]]
            if (o["report"], o["offset"]) != (c["led"]["report"], c["led"]["offset"]):
                print("DIFF", aid, i["id"], "ancien", hex(o["report"]), o["offset"], "atlas", hex(c["led"]["report"]), c["led"]["offset"])
json.dump({"_source": "Atlas kontrol-s8-protocol (gusgustavodj), CC BY 4.0", "controls": controls},
          open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
n_led = sum(1 for c in controls.values() if c["led"])
print(len(controls), "contrôles,", n_led, "avec LED ;", sum(len(c["inputs"]) for c in controls.values()), "entrées")
print([ (k,c['name'],c['part']) for k,c in list(controls.items())[:6]])
print("sans entrée :", [k for k,c in controls.items() if not c["inputs"]])
