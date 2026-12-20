#!/usr/bin/env python3
"""Run the location and spatial passes unchanged with another local Ollama model or sampling settings, for comparison.

Only the model tag and the named options change (e.g. temperature, presence_penalty); prompts, chunking, batches,
candidates, labels and verification are the passes' own. Thinking stays off (the passes send think=false).
Each run goes to its own folder, never the Index chapter folders:
  OUT/<run name>/<NNN title>/<NNN> locations|spatial.md/.json   parsed outputs (settings inside: model, options, prompt hash)
  OUT/<run name>/raw_responses.jsonl                              every model reply, verbatim, with its timing
  OUT/<run name>/run.json                                         model, digest, options, prompt hashes, wall time per pass

Usage (repo root; local Ollama only):
  python3 tools/chapter-index/model_eval.py --ledger DIR --out DIR --run NAME --model TAG --chapter KEY
      [--option temperature=0 --option presence_penalty=0 ...]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import object_pass  # noqa: E402
import spatial_pass  # noqa: E402


def digest(model: str) -> str | None:
    req = urllib.request.Request("http://localhost:11434/api/tags")
    for m in json.load(urllib.request.urlopen(req, timeout=30))["models"]:
        if m["name"] == model:
            return m["digest"]
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for f in ("--ledger", "--out", "--run", "--model", "--chapter"):
        ap.add_argument(f, required=True)
    ap.add_argument("--option", action="append", default=[], help="name=number, overrides one Ollama option")
    a = ap.parse_args(argv)
    if not digest(a.model):
        print(f"{a.model} is not installed in the local Ollama", file=sys.stderr)
        return 2
    opts = dict(object_pass.OPTIONS)
    for o in a.option:
        k, v = o.split("=", 1)
        if k not in opts:
            print(f"unknown option {k}; the passes set {sorted(opts)}", file=sys.stderr)
            return 2
        opts[k] = float(v) if "." in v else int(v)
    object_pass.MODEL, object_pass.OPTIONS = a.model, opts  # the passes read both at call time
    root = os.path.join(a.out, a.run)
    os.makedirs(root, exist_ok=True)
    raw_path = os.path.join(root, "raw_responses.jsonl")
    real_chat, current = object_pass.chat, {"pass": None}

    def logged_chat(user, think, prompt=object_pass.PROMPT, model=None, options=None):
        c = real_chat(user, think, prompt, model, options)
        with open(raw_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"pass": current["pass"], "model": a.model,
                                 "prompt_sha": hashlib.sha256(prompt.encode()).hexdigest()[:12],
                                 "user_sha": hashlib.sha256(user.encode()).hexdigest()[:12], **c},
                                ensure_ascii=False) + "\n")
        return c

    object_pass.chat = logged_chat
    real_chat("[1] warm-up.", False, "Reply with OK.")  # load the model so the first timed call does not pay for it
    info = {"model": a.model, "digest": digest(a.model), "options": opts, "think": False, "chapter": a.chapter,
            "prompt_sha": {"locations": hashlib.sha256(object_pass.LOCATIONS_PROMPT.encode()).hexdigest()[:12],
                           "spatial": hashlib.sha256(spatial_pass.PROMPT.encode()).hexdigest()[:12]},
            "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "wall_seconds": {}, "exit": {}}
    loc_opts = [x for k, v in opts.items() for x in ("--option", f"{k}={v}")]
    for name, run in (("locations", lambda: object_pass.main(["--ledger", a.ledger, "--out", root, "--kind",
                                                              "locations", "--chapter", a.chapter,
                                                              "--model", a.model, *loc_opts])),
                      ("spatial", lambda: spatial_pass.main(["--ledger", a.ledger, "--out", root,
                                                             "--chapter", a.chapter]))):
        current["pass"] = name
        t = time.time()
        info["exit"][name] = run()
        info["wall_seconds"][name] = round(time.time() - t, 1)
    json.dump(info, open(os.path.join(root, "run.json"), "w", encoding="utf-8"), indent=1)
    print(json.dumps(info["wall_seconds"]), info["exit"])
    return max(info["exit"].values())


if __name__ == "__main__":
    sys.exit(main())
