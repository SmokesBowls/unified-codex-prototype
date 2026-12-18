#!/bin/bash
# Start a throwaway Obsidian on a COPY of a vault, under a virtual screen, with its own config dir,
# debugging port 9333 for cdp.mjs, and plugins pointed (by you) at the Ollama tap on 11500.
# Usage: start.sh WORKDIR   (WORKDIR/vault = the vault copy; never point this at a real vault)
set -e
W=$(realpath "$1"); D=$(dirname "$(realpath "$0")")
mkdir -p "$W/cfg/obsidian"
python3 -c "import json,time,sys;json.dump({'vaults':{'a1b2c3d4e5f60718':{'path':sys.argv[1],'ts':int(time.time()*1000),'open':True}}},open(sys.argv[2],'w'))" "$W/vault" "$W/cfg/obsidian/obsidian.json"
cp -n ~/.config/obsidian/obsidian-*.asar "$W/cfg/obsidian/" 2>/dev/null || true
python3 "$D/ollama_tap.py" 11500 "$W/tap.log" --allow-openrouter-headers > "$W/tap.err" 2>&1 &
XDG_CONFIG_HOME="$W/cfg" exec xvfb-run -a -s "-screen 0 1600x1000x24" electron43 /usr/lib/obsidian/app.asar --remote-debugging-port=9333 --remote-allow-origins='*' > "$W/obsidian.log" 2>&1
