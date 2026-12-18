"""EXPERIMENTAL 1v1 arena match from Test Bench notes; EngAIn resolves everything.

Builds an EngAIn match input and runs EngAIn's tier2.godotsim.arena_match.run_match:
  - combatants: two Entities rows of MATH TEST NUMBERS worked examples (attributes, armor)
  - one Test Bench configuration, the same one `testbench.py load --math` gives the live runtime:
      the Test Bench note's rows (TP capacity, action costs) + the math note's combat.* / arena.* rows (test column)
Profiles, scenes and campaign state are never read or written; the only file written is the match log (out/arena/).

Usage (repo root):
  python3 integration/engain/arena_match.py A B [--bench NOTE] [--tp bench|equal:N|attributes] [--seed N]
                                              [--power NAME=N ...] [--out FILE]
A is the player side, B the enemy side. Each fights with action.basic_attack; --power is its weapon damage
(default 0 = unarmed: raw damage is STR only). --tp replaces the bench note's tp.capacity rows:
  bench (default) keep them; equal:N everyone N; attributes one character row each, TP_round = floor(tp_base +
  AGI x tp_per_agi) from the math note (§3.3).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import test_numbers as tn  # noqa: E402
import testbench as tb  # noqa: E402


def combatant(rows, name, side, power):
    row = next((r for r in rows if r["entity"] == name), None)
    if row is None:
        raise SystemExit(f"no entity {name!r} in the math note (have: {', '.join(r['entity'] for r in rows)})")
    return {"id": name, "side": side, "attributes": {k: float(row[k]) for k in tn.ATTRS},
            "armor": float(row["armor"] or 0), "resist": {},
            "abilities": {"action.basic_attack": {"kind": "physical", "power": power}}}


def tp_rows(mode, combatants, math_note):
    if mode == "bench":
        return None
    if mode.startswith("equal:"):
        return [{"key": "arena tp equal", "parameter": "tp.capacity", "scope": "global", "target": "",
                 "value": int(mode.split(":", 1)[1])}]
    if mode == "attributes":
        coef = {r["coefficient"]: float(r["test"]) for r in tn.read_tables(math_note)["Coefficients"]}
        return [{"key": f"arena tp {c['id']}", "parameter": "tp.capacity", "scope": "character", "target": c["id"],
                 "value": int(coef["tp_base"] + math.floor(c["attributes"]["AGI"] * coef["tp_per_agi"]))}
                for c in combatants]
    raise SystemExit(f"--tp must be bench, equal:N or attributes, got {mode!r}")


def build_match(math_note, a, b, bench_note, seed=0, power=None, vault=None, tp="bench", registry=None):
    power = power or {}
    ents = tn.read_tables(math_note)["Entities"]
    combatants = [combatant(ents, a, "player", power.get(a, 0.0)), combatant(ents, b, "enemy", power.get(b, 0.0))]
    raw, problems = tb.note_to_config(bench_note, vault)
    if problems:
        raise SystemExit("Test Bench note: " + "; ".join(problems))
    rows, _ = tn.bench_rows(math_note, registry)
    override = tp_rows(tp, combatants, math_note)
    kept = [r for r in raw["overrides"] if override is None or r["parameter"] != "tp.capacity"]
    bench = {**raw, "overrides": kept + (override or []) + rows}
    return {"seed": seed, "test_bench": bench, "combatants": combatants}


def summary(res):
    lines = [f"initiative: {' > '.join(res['log'][0]['order'])}"]
    for e in res["log"][1:]:
        if e["type"] == "turn_start":
            lines.append(f"-- turn {e['turn']}" + (f"  ({'; '.join(e['notes'])})" if e["notes"] else ""))
        elif e["type"] == "action":
            h = e["resolution"]
            lines.append(f"   {e['actor']} -> {e['target']}: {h['outcome']}"
                         f" (hit {h['hit_pct']:g}% roll {h['hit_roll']:.1f})"
                         + (f" {h['amount']:g} dmg, {e['target']} HP {e['target_hp']:g}" if h["amount"] else "")
                         + ("".join(f" [{a['type']}]" for a in e["alerts"] if a["type"] == "entity_died")))
        else:
            lines.append(f"   {e}")
    r = res["result"]
    lines.append(f"result: {', '.join(r['winners']) or 'no winner'} ({r['reason']}, {r['turns']} turns)")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="EXPERIMENTAL 1v1 arena match")
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--math", default=tn.NOTE)
    ap.add_argument("--bench", default="PLACEHOLDER mechanics check", help="Test Bench note (path or name)")
    ap.add_argument("--tp", default="bench")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--power", action="append", default=[], metavar="NAME=N")
    ap.add_argument("--vault", default=os.path.join(tb.ROOT, "codex_vault"))
    ap.add_argument("--engain", default=tb.ENGAIN)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    power = {}
    for p in a.power:
        name, _, n = p.rpartition("=")
        power[name] = float(n)
    gb = tb.engain(a.engain)
    match = build_match(a.math, a.a, a.b, tb.note_path(a.vault, a.bench), a.seed, power, a.vault, a.tp,
                        gb.load_registry())
    from tier2.godotsim.arena_match import run_match
    res = run_match(match)
    out = a.out or os.path.join(tb.ROOT, "out", "arena", f"{a.a}_vs_{a.b}_seed{a.seed}.json".replace(" ", "_"))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"match": match, **res}, fh, indent=1)
    print(summary(res))
    print("log:", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
