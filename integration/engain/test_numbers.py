"""Run the worked examples of MATHEMATICAL GAME SYSTEM TEST NUMBERS and sort every result into one of three kinds.

  calculation  the formulas with the note's `spec` coefficients must reproduce the numbers the spec states;
               a FAIL is wrong arithmetic (in this runner, or in the spec's own text)
  contract     a rule the spec declares, checked against the owner's locked gameplay decisions
  balance      the formulas with the note's `test` coefficients: arithmetic is right, the play may still be bad

The spec is an experimental balance reference, not a gameplay contract. Every coefficient lives in the note
(codex_vault/Test Bench/MATH TEST NUMBERS worked examples.md); edit a `test` value and run again. Nothing here
touches the runtime, production balance, profiles or the manuscript.

Usage (repo root): python3 integration/engain/test_numbers.py [NOTE] [--json]
Exit code 1 when any calculation or contract result fails (balance results are reported, never fatal).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NOTE = os.path.join(ROOT, "codex_vault", "Test Bench", "MATH TEST NUMBERS worked examples.md")
ATTRS = ("STR", "AGI", "CON", "PER", "INT", "WIL", "END")
DERIVED = ("HP", "stamina", "TP", "reaction_ms", "carry_kg")
# Owner's locked decisions, 2026-12-14 (~/Downloads/TASK6_LOCKED_DECISIONS_2026-12-14.md): rule -> (allowed, why)
LOCKED = {
    "hp_zero": (lambda v: v.strip().lower() == "death", "HP 0 = death unless a declared protective mechanic intervenes"),
    "round_seconds": (lambda v: v.strip() == "", "no turn-to-seconds conversion"),
    "cooldown_seconds_per_tp": (lambda v: v.strip() == "", "no turn-to-seconds conversion"),
    "real_time_bridge": (lambda v: v.strip().lower() in ("", "no"), "Act I is turn-based only; real time deferred"),
}


def read_tables(path):
    """{section heading: [row dict, ...]} for every markdown table in the note."""
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().split("\n")
    out, head, i = {}, None, 0
    while i < len(lines):
        m = re.match(r"^## (.+?)\s*$", lines[i])
        if m:
            head = m.group(1)
        if head and lines[i].startswith("|"):
            cols = [c.strip() for c in lines[i].strip().strip("|").split("|")]
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                cells = [c.strip() for c in lines[j].strip().strip("|").split("|")]
                out.setdefault(head, []).append(dict(zip(cols, cells + [""] * (len(cols) - len(cells)))))
                j += 1
            i = j
            continue
        i += 1
    return out


def bench_rows(path, registry):
    """(Test Bench override rows, names left out) from the note's `test` coefficients and Arena settings.

    Only names EngAIn registers (combat_coefficients, arena_settings) become rows; the rest of the note (carry,
    reaction time, Void, movement...) is spec arithmetic EngAIn doesn't consume yet. Every row is global scope.
    """
    t = read_tables(path)
    names = set(registry.get("combat_coefficients", {}).get("names", []))
    settings = registry.get("arena_settings", {}).get("settings", {})
    rows, skipped = [], []
    for r in t["Coefficients"]:
        if r["coefficient"] in names:
            rows.append({"key": f"math {r['coefficient']}", "parameter": f"combat.{r['coefficient']}",
                         "scope": "global", "target": "", "value": r["test"]})
        else:
            skipped.append(r["coefficient"])
    for r in t["Arena settings"]:
        if r["setting"] in settings:
            rows.append({"key": f"math {r['setting']}", "parameter": f"arena.{r['setting']}",
                         "scope": "global", "target": "", "value": r["value"]})
        else:
            skipped.append(r["setting"])
    return rows, skipped


def num(s):
    return float(s) if s not in ("", None) else None


def derived(e, c):
    return {
        "HP": e["CON"] * c["hp_per_con"] + e["STR"] * c["hp_per_str"],
        "stamina": e["END"] * c["stamina_per_end"] + e["CON"] * c["stamina_per_con"],
        "TP": c["tp_base"] + math.floor(e["AGI"] * c["tp_per_agi"]),
        "reaction_ms": max(c["reaction_min_ms"], c["reaction_base_ms"] - e["AGI"] * c["reaction_per_agi_ms"]
                           - e["PER"] * c["reaction_per_per_ms"]),
        "carry_kg": e["STR"] * c["carry_kg_per_str"],
    }


def hit_pct(att, dfn, c):
    return min(c["hit_max_pct"], max(c["hit_min_pct"], c["hit_base_pct"] + (att["PER"] - dfn["AGI"]) * c["hit_per_point_pct"]))


def evasion_pct(dfn, c):
    return min(c["evasion_max_pct"], max(0, dfn["AGI"] * c["evasion_per_agi_pct"] + dfn["PER"] * c["evasion_per_per_pct"]))


def net_damage(raw, dfn, c):
    return max(1, (raw - dfn["armor"]) * (1 - dfn["CON"] / (dfn["CON"] + c["con_mitigation_k"])))


def scenarios(ent, c):
    g, o, h, s = ent["Geralt"], ent["Anunnaki Overseer"], ent["Enslaved Reptilian Hero"], ent["Sythara"]
    raw = g["STR"] + c["cleaver_damage"]
    return {
        "scenario_a_hit_pct": hit_pct(g, o, c),
        "scenario_a_raw_damage": raw,
        "scenario_a_barrier_after": o["barrier"] - raw,
        "scenario_a_overseer_hp_after": derived(o, c)["HP"] - c["telekinetic_damage"],
        "scenario_b_evasion_pct": evasion_pct(s, c),
        "scenario_b_net_damage": round(net_damage(c["rifle_damage"], s, c), 2),
        "barrier_cooldown_ticks": c["barrier_cooldown_s"] * 1000 / c["tick_ms"],
    }


def run(path):
    t = read_tables(path)
    spec = {r["coefficient"]: float(r["spec"]) for r in t["Coefficients"]}
    test = {r["coefficient"]: float(r["test"]) for r in t["Coefficients"]}
    ent, stated = {}, {}
    for r in t["Entities"]:
        ent[r["entity"]] = {k: float(r[k]) for k in ATTRS + ("void", "barrier", "armor")}
        stated[r["entity"]] = {k: num(r[k]) for k in DERIVED}
    results = []

    def add(kind, check, ok, detail):
        results.append({"kind": kind, "check": check, "result": "PASS" if ok else "FAIL", "detail": detail})

    for name, e in ent.items():
        got = derived(e, spec)
        for k, want in stated[name].items():
            if want is not None:
                add("calculation", f"{name} {k}", math.isclose(got[k], want, abs_tol=0.01), f"stated {want:g}, formula {got[k]:g}")
    got = scenarios(ent, spec)
    for r in t["Stated results"]:
        want = float(r["expected"])
        add("calculation", r["check"], math.isclose(got[r["check"]], want, abs_tol=0.01),
            f"stated {want:g}, formula {got[r['check']]:g} ({r['spec ref']})")

    for r in t["Declared rules"]:
        allowed, why = LOCKED[r["rule"]]
        add("contract", r["rule"], allowed(r["spec says"]), f"spec: {r['spec says']!r}; locked: {why} ({r['spec ref']})")

    # balance: same formulas, test coefficients
    ticks_per_s = 1000 / test["tick_ms"]
    for name, e in ent.items():
        hp = derived(e, test)["HP"]
        over = e["void"] - e["WIL"] * test["void_safe_per_wil"]
        if e["void"]:
            dies = over > 0 and hp / (over * ticks_per_s) < 1
            add("balance", f"{name} holding a full Void pool", not dies,
                f"safe limit {e['WIL'] * test['void_safe_per_wil']:g}, pool {e['void']:g}, "
                + (f"self-damage {over * ticks_per_s:g} HP/s vs {hp:g} HP: dead in {hp / (over * ticks_per_s):.3f} s"
                   if over > 0 else "no self-damage"))
    base = ent["Human baseline"]
    mps = test["move_base_mps"] + base["AGI"] * test["move_per_agi_mps"] + base["STR"] * test["move_per_str_mps"]
    results.append({"kind": "balance", "check": "Human baseline movement", "result": "OBSERVE",
                    "detail": f"{mps:g} m/s = {math.floor(mps * test['squares_per_mps'])} grid squares per turn"})
    for k, v in scenarios(ent, test).items():
        results.append({"kind": "balance", "check": k, "result": "OBSERVE", "detail": f"{v:g} with test coefficients"})
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("note", nargs="?", default=NOTE)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    results = run(a.note)
    if a.json:
        print(json.dumps(results, indent=2))
    else:
        for kind in ("calculation", "contract", "balance"):
            rows = [r for r in results if r["kind"] == kind]
            fails = sum(r["result"] == "FAIL" for r in rows)
            print(f"\n{kind.upper()}  ({len(rows)} checks, {fails} failed)")
            for r in rows:
                if r["result"] != "PASS" or kind != "calculation":
                    print(f"  {r['result']:7} {r['check']}: {r['detail']}")
    return 1 if any(r["result"] == "FAIL" and r["kind"] != "balance" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
