"""SheetSmith Gameplay Test Bench note <-> EngAIn test configuration.

A Test Bench note (layout "Ob-Scene Test Bench", kept in codex_vault/Test Bench/) holds test-only overrides of
gameplay values: one table row per override, bound by its columns (parameter, scope, target, value). EngAIn owns
the meaning: tier1/engainos/aproom/gameplay_balance.py validates every row against its registry, and the runtime
applies a loaded configuration at the next tick boundary, through the governance gateway.

Nothing here writes production values, profiles or manuscript text. The only note writes are to Test Bench notes:
`original` fills the original column; `reset` removes override rows.

Usage (from the repo root):
  python3 integration/engain/testbench.py check   NOTE
  python3 integration/engain/testbench.py compile NOTE [--out FILE]   (default out/testbench/<config_id>.json)
  python3 integration/engain/testbench.py compare NOTE [NOTE2]        (NOTE2 omitted: compare with production)
  python3 integration/engain/testbench.py original NOTE
  python3 integration/engain/testbench.py reset   NOTE [ROW ...]      (no ROW: every override row)
  python3 integration/engain/testbench.py load    NOTE --runtime URL [--actor ID] [--tier N]
  check / compile / load accept --math [NOTE]: add the combat.* and arena.* rows from the math Test Bench note
  (default: MATH TEST NUMBERS worked examples), the values EngAIn resolves combat with
  python3 integration/engain/testbench.py clear   --runtime URL [--actor ID] [--tier N]
NOTE is a path or a note name in codex_vault/Test Bench/. Common options: --vault DIR, --engain DIR.
Exit code 1 on any validation error or refused request.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
LAYOUT = "Ob-Scene Test Bench"
FOLDER = "Test Bench"
ENGAIN = "/home/mytruelove/Desktop/burdens_of_a_forgotten_past/EngAIn"
# table label -> parameter prefix it accepts (a row in the wrong tab is an error, not silently moved)
CATEGORIES = {"Turn points": ("tp.",), "Action costs": ("action.",),
              "Resource consumption and recovery": ("resource.",)}
FRONT = re.compile(r"\A---\n(.*?)\n---\n", re.S)
SECTION = re.compile(r"^## (.+?)\s*$", re.M)


def engain(path):
    if path not in sys.path:
        sys.path.insert(0, path)
    from tier1.engainos.aproom import gameplay_balance
    return gameplay_balance


def note_path(vault, ref):
    if os.path.isfile(ref):
        return ref
    p = os.path.join(vault, FOLDER, ref if ref.endswith(".md") else ref + ".md")
    if not os.path.isfile(p):
        raise SystemExit(f"no Test Bench note {ref!r} (looked in {os.path.join(vault, FOLDER)})")
    return p


def read_note(path):
    """(frontmatter text, body) of a note, refusing anything that is not a Test Bench note."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    m = FRONT.match(text)
    if not m or not re.search(rf"^sheet-layout:\s*{re.escape(LAYOUT)}\s*$", m.group(1), re.M):
        raise SystemExit(f"{path}: not a Test Bench note (frontmatter needs 'sheet-layout: {LAYOUT}')")
    return text[:m.end()], text[m.end():]


def layout_scopes(vault):
    with open(os.path.join(vault, "Sheetsmith layouts", LAYOUT + ".sheetsmith"), encoding="utf-8") as fh:
        spec = json.load(fh)
    found = []

    def walk(cs):
        for c in cs:
            for col in c.get("columns", []):
                if col["key"] == "scope":
                    found.append(col["levels"])
            walk(c.get("children", []))
    walk(spec["components"])
    return found[0]


HEADING = re.compile(r"^## (.+?)\s*$")


def _cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def rewrite(body, edit):
    """Rebuild the body line by line; edit(label, header, rows) -> rows for each category table, or None to keep."""
    lines, out, label, i = body.split("\n"), [], None, 0
    while i < len(lines):
        m = HEADING.match(lines[i])
        if m:
            label = m.group(1)
        if label in CATEGORIES and lines[i].strip().startswith("|"):
            j = i
            while j < len(lines) and lines[j].strip().startswith("|"):
                j += 1
            header, rows = _cells(lines[i]), [_cells(l) for l in lines[i + 2:j]]
            new = edit(label, header, rows)
            out.extend(render_table(header, new).split("\n") if new is not None else lines[i:j])
            i = j
            continue
        out.append(lines[i])
        i += 1
    return "\n".join(out)


def tables(body):
    found = []
    rewrite(body, lambda label, header, rows: found.append((label, header, rows)))
    return found


def render_table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(r + [""] * (len(header) - len(r))) + " |" for r in rows]
    return "\n".join(out)


def passport(body):
    sys.path.insert(0, ROOT)
    from codex.sheet import sections
    values, problems = sections(body)
    return values.get("Identity", {}), problems


def note_to_config(path, vault):
    """(raw configuration, problems found while reading the note itself)."""
    _, body = read_note(path)
    ident, problems = passport(body)
    scopes = layout_scopes(vault)
    overrides = []
    for label, header, rows in tables(body):
        for r in rows:
            row = dict(zip(header, r + [""] * (len(header) - len(r))))
            key = r[0]
            where = f"{label} / {key}"
            try:
                scope = scopes[int(row.get("scope") or 0)]
            except (ValueError, IndexError):
                scope = None
                problems.append(f"{where}: scope {row.get('scope')!r} is not one of the layout's choices")
            param = row.get("parameter", "")
            if param and not param.startswith(CATEGORIES[label]):
                problems.append(f"{where}: parameter {param!r} belongs in another tab "
                                f"(this tab takes {', '.join(CATEGORIES[label])}*)")
            overrides.append({"key": key, "parameter": param, "scope": "" if scope in (None, "—") else scope,
                              "target": row.get("target", ""), "value": row.get("value", "")})
    config = {"schema": "engain.gameplay_test_config.v1", "test_only": True,
              "config_id": ident.get("config_id") or "", "overrides": overrides}
    return config, problems


def with_math(raw, math_note, gb):
    """The configuration plus the math note's combat rows (test column), as one Test Bench configuration."""
    import test_numbers
    rows, _ = test_numbers.bench_rows(math_note, gb.load_registry())
    return {**raw, "overrides": raw["overrides"] + rows}


def validated(path, vault, gb, math_note=None):
    raw, problems = note_to_config(path, vault)
    if math_note:
        raw = with_math(raw, math_note, gb)
    errors, config = gb.validate_config(raw)
    return problems + errors, config


def production_rows(gb):
    return {(v["parameter"], v["scope"], v.get("target", "")): v["value"] for v in gb.load_production()["values"]}


def rewrite_tables(path, edit):
    front, body = read_note(path)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(front + rewrite(body, edit))


def post(url, body):
    req = urllib.request.Request(url.rstrip("/") + "/command", data=json.dumps(body).encode(),
                                 method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"{}")


def show(v):
    return "—" if v is None else f"{v:g}" if isinstance(v, (int, float)) else str(v)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=["check", "compile", "compare", "original", "reset", "load", "clear"])
    ap.add_argument("notes", nargs="*")
    ap.add_argument("--vault", default=os.path.join(ROOT, "codex_vault"))
    ap.add_argument("--engain", default=ENGAIN)
    ap.add_argument("--out")
    ap.add_argument("--runtime")
    ap.add_argument("--actor", default="owner")
    ap.add_argument("--tier", type=int, default=2)
    ap.add_argument("--math", nargs="?", const="MATH TEST NUMBERS worked examples",
                    help="add combat.* / arena.* rows from this math Test Bench note")
    a = ap.parse_args(argv)
    gb = engain(a.engain)
    who = {"actor_id": a.actor, "actor_authority_tier": a.tier, "reality_mode": "DRAFT"}

    if a.command == "clear":
        if not a.runtime:
            raise SystemExit("clear needs --runtime URL")
        status, body = post(a.runtime, {"command": "testbench/clear", **who})
        print(status, json.dumps(body))
        return 0 if status == 200 else 1
    if not a.notes:
        raise SystemExit(f"{a.command} needs a NOTE")
    path = note_path(a.vault, a.notes[0])

    if a.command in ("check", "compile", "load"):
        errors, config = validated(path, a.vault, gb, note_path(a.vault, a.math) if a.math else None)
        if errors:
            print(f"{path}: {len(errors)} problem(s)")
            for e in errors:
                print("  -", e)
            return 1
        print(f"{config['config_id']} revision {config['revision']}: {len(config['overrides'])} override(s), test only")
        if a.command == "compile":
            out = a.out or os.path.join(ROOT, "out", "testbench", config["config_id"] + ".json")
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "w", encoding="utf-8") as fh:
                json.dump(config, fh, indent=2)
                fh.write("\n")
            print("wrote", out)
        if a.command == "load":
            if not a.runtime:
                raise SystemExit("load needs --runtime URL")
            status, body = post(a.runtime, {"command": "testbench/apply", "config": config, **who})
            print(status, json.dumps(body))
            return 0 if status == 200 and body.get("status") != "invalid_test_config" else 1
        return 0

    if a.command == "compare":
        errors, left = validated(path, a.vault, gb)
        if len(a.notes) > 1:
            more, right = validated(note_path(a.vault, a.notes[1]), a.vault, gb)
            errors += more
            names = (left or {}).get("config_id", "A"), (right or {}).get("config_id", "B")
        else:
            right = {"overrides": gb.load_production()["values"]}
            names = ((left or {}).get("config_id", "A"), "production")
        if errors:
            print("\n".join("  - " + e for e in errors))
            return 1
        diff = gb.compare(left, right)
        print(f"{'parameter':40} {'scope':10} {'target':20} {names[0]:>14} {names[1]:>14}")
        for d in diff:
            print(f"{d['parameter']:40} {d['scope']:10} {d['target'] or '':20} {show(d['a']):>14} {show(d['b']):>14}")
        print(f"{len(diff)} difference(s)")
        return 0

    scopes = layout_scopes(a.vault)
    prod = production_rows(gb)
    if a.command == "original":
        def fill(label, header, rows):
            col = {h: i for i, h in enumerate(header)}
            for r in rows:
                r += [""] * (len(header) - len(r))
                try:
                    scope = scopes[int(r[col["scope"]] or 0)]
                except (ValueError, IndexError):
                    scope = ""
                r[col["original"]] = show(prod.get((r[col["parameter"]], scope, r[col["target"]])))
            return rows
        rewrite_tables(path, fill)
        print(f"filled the original column from production ({len(prod)} approved value(s))")
        return 0

    if a.command == "reset":
        wanted = set(a.notes[1:])
        removed = []

        def drop(label, header, rows):
            keep = []
            for r in rows:
                (removed if not wanted or r[0] in wanted else keep).append((label, r) if not wanted or r[0] in wanted
                                                                           else r)
            return keep
        rewrite_tables(path, drop)
        print(f"removed {len(removed)} override row(s); the approved value (if any) applies again:")
        for label, r in removed:
            print(f"   {label}: | " + " | ".join(r) + " |")
        missing = wanted - {r[0] for _, r in removed}
        if missing:
            print("no such row:", ", ".join(sorted(missing)))
            return 1
        return 0


if __name__ == "__main__":
    sys.exit(main())
