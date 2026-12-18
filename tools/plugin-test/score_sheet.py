# Score one Ob-Scene Character note against Jorik's source lines. Usage: score_sheet.py NOTE SOURCE VAULT
# structure: SheetSmith's own reader (read_sections.js) + expected headings; facts: rough word-overlap heuristic, not a proof.
import json, re, subprocess, sys, os
note, source, vault = sys.argv[1:4]
H = ["Identity","Vitality","Carrying capacity","Solid","Diagonal movement","Actions","Body","Movement","Senses","Temperament","Starting items","Starting knowledge","Appearance","Traits","Backstory"]
t = open(note, encoding="utf-8").read(); src = open(source, encoding="utf-8").read().lower()
heads = re.findall(r"^## (.+?)\s*$", t, re.M)
tmp = os.path.join(vault, "_score_tmp.md"); open(tmp, "w").write(t if t.startswith("---") else "---\nsheet-layout: Ob-Scene Character\n---\n" + t)
r = subprocess.run(["node", os.path.join(os.path.dirname(__file__), "read_sections.js"), vault, "_score_tmp.md", "Ob-Scene Character"], capture_output=True, text=True).stdout; os.remove(tmp)
parsed = {l.split(" (")[0]: l for l in r.splitlines()}
ok = [h for h in H if h in parsed and ": ok " in parsed[h]]
items = []
m = re.search(r"## Starting items\n(.*?)(\n## |\Z)", t, re.S)
for row in (m.group(1) if m else "").splitlines():
    cells = [c.strip() for c in row.strip().strip("|").split("|")]
    if len(cells) >= 2 and cells[0] and not set(cells[0]) <= set("-:") and cells[0].lower() != "item":
        name = re.sub(r"[\[\]]", "", cells[0]).lower()
        words = [w for w in re.findall(r"[a-z]+", name) if len(w) > 2]
        items.append({"item": cells[0], "in_source": bool(words) and all(w.rstrip("s") in src for w in words), "qty": cells[1] if len(cells) > 1 else "",
                      "qty_stated": (cells[1] if len(cells) > 1 else "") in ("", "1") or bool(re.search(r"\b(%s)\b" % {"2":"two","3":"three","4":"four","5":"five","10":"ten","12":"twelve","20":"twenty"}.get(cells[1], "zzz"), src))})
prose = []
for sec in ["Starting knowledge","Appearance","Traits","Backstory"]:
    m = re.search(rf"## {sec}\n(.*?)(\n## |\Z)", t, re.S)
    for s in re.split(r"(?<=[.!?])\s+|\n-\s*|\n", m.group(1) if m else ""):
        w = [x for x in re.findall(r"[a-z']+", s.lower()) if len(x) > 3]
        if len(w) >= 3: prose.append({"section": sec, "sentence": s.strip()[:120], "overlap": round(sum(x in src for x in w) / len(w), 2)})
ident = re.search(r"archetype:\s*(.*)", t)
print(json.dumps({"headings_ok": heads == H, "sections_read_by_sheetsmith": f"{len(ok)}/{len(H)}", "has_layout_line": t.startswith("---\nsheet-layout:"),
  "archetype": ident.group(1).strip() if ident else None, "items": items,
  "unsupported_items": sum(not i["in_source"] for i in items), "invented_qty": sum(not i["qty_stated"] for i in items),
  "prose_sentences": len(prose), "low_overlap_sentences": [p for p in prose if p["overlap"] < 0.6]}, indent=1))
