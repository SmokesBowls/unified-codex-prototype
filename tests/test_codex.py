"""Tests for the unified Codex prototype. Read-only against the Downloads manuscript; all writes go to temp dirs.

Run from the workspace root:  python3 -m pytest -q -p no:cacheprovider tests
"""
import copy
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.dont_write_bytecode = True
sys.path[:0] = [ROOT, os.path.join(ROOT, "build")]

from codex import evidence as ev  # noqa: E402
from codex.compile import compile_vault  # noqa: E402
from codex.legacy import read_legacy  # noqa: E402
import import_registry as imp  # noqa: E402
from vault_support import write_support  # noqa: E402

DATASET = "/mnt/data-drive/EngAIn_Recovery/CH030_WORLD_REGISTRIES_DOWNLOADS"
GODOT_DREAM = "/mnt/data-drive/Ob-Scene-EngAIn/godot-dream"
LEGACY_SAMPLE = ("/mnt/data-drive/Aaaburdensbook-main/old/BurdensBook/act01/chapter_00_intro/intro_01_pro_cinnamatic/"
                 "codex triggers /factions/annunaki_dignitaries.md")


def edit_prop(path, key, new_line):
    txt = open(path, encoding="utf-8").read()
    txt2, n = re.subn(rf"(?m)^{re.escape(key)}:.*$", new_line, txt, count=1)
    assert n == 1, (path, key)
    open(path, "w", encoding="utf-8").write(txt2)


class CodexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ms_root, _ = ev.resolve_manuscript_root()
        cls.tmp = tempfile.mkdtemp(prefix="codex_test_")
        cls.base = os.path.join(cls.tmp, "base_vault")
        i = imp.Importer(DATASET, cls.ms_root).run()
        i.write(cls.base)
        write_support(cls.base)
        cls.good = compile_vault(cls.base, cls.ms_root)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def vault(self):
        d = tempfile.mkdtemp(dir=self.tmp)
        v = os.path.join(d, "v")
        shutil.copytree(self.base, v)
        return v

    def errors(self, vault, root=None):
        return compile_vault(vault, root or self.ms_root)["validation"]["errors"]

    # --- the prototype's required demonstrations ---
    def test_generated_vault_validates_and_all_evidence_verifies(self):
        v = self.good["validation"]
        self.assertTrue(v["ok"], v["errors"][:5])
        self.assertEqual(set(v["evidence_status"]), {"ok"})
        self.assertGreater(v["evidence_status"]["ok"], 300)

    def test_browsable_structures_present(self):
        c, views = self.good["counts"], self.good["views"]
        for cat, n in {"character": 18, "location": 16, "object": 10, "faction": 4, "event": 7}.items():
            self.assertEqual(c[cat], n)
        self.assertEqual([t["title"] for t in views["location_tree"]], ["Earth"])
        self.assertIn("proposed.obj.dragon_mail", views["inventory"]["proposed.char.geralt"])
        self.assertGreater(len(views["faction_members"]["proposed.faction.liberation_movement"]), 5)
        multi = [e for e in views["events"] if len(e["participants"]) > 1 and e["locations"]]
        self.assertEqual(len(multi), 7)
        self.assertTrue(any(len(e["locations"]) > 1 for e in views["events"]), "an event spans several locations")

    def test_world_fact_and_design_are_separated(self):
        for r in self.good["records"]:
            if r["category"] in ("game_blueprint", "explore_blueprint", "environment"):
                self.assertEqual(r["properties"]["basis"], "design")
                self.assertEqual(r["properties"]["canon_status"], "design_decision")
        for a in self.good["assertions"]:
            if a["properties"]["basis"] == "world_fact":
                self.assertTrue(a["evidence"]["assertion"])
        geralt = next(r for r in self.good["records"] if r["record_ref"] == "proposed.char.geralt")
        self.assertEqual(geralt["properties"]["stats_max_hp_basis"], "design")
        self.assertEqual(geralt["properties"]["species_basis"], "world_fact")

    def test_reference_kinds_stay_distinct(self):
        for r in self.good["records"]:
            self.assertIn("path", r["document_ref"])                       # document reference
            self.assertTrue(r["record_ref"])                               # record reference (origin id)
            if r["category"] in ("character", "location", "object", "faction"):
                self.assertIsNone(r["entity_id"])                          # world entity: EngAInOS only

    def test_evidence_spans_are_not_fact_ids(self):
        uses = {}
        for a in self.good["assertions"]:
            for e in a["evidence"]["assertion"]:
                uses.setdefault(e["ref"], set()).add(a["record_ref"])
        self.assertTrue(any(len(s) > 1 for s in uses.values()), "one span supports several facts")
        self.assertTrue(any(len(a["evidence"]["assertion"]) > 1 for a in self.good["assertions"]), "one fact, several spans")

    def test_link_verification_applied(self):
        ev5 = next(e for e in self.good["views"]["events"] if e["event"] == "proposed.event.030_5_theft_plan")
        self.assertNotIn("proposed.char.zaron", ev5["participants"])
        rec5 = next(r for r in self.good["records"] if r["record_ref"] == "proposed.event.030_5_theft_plan")
        self.assertEqual(len(rec5["properties"]["participants_rejected"]), 2)
        ev6 = next(e for e in self.good["views"]["events"] if e["event"] == "proposed.event.030_6_theft_and_crash")
        self.assertIn("proposed.char.anunnaki_city_crew", ev6["participants"])

    def test_machine_output_independent_of_obsidian(self):
        v = self.vault()
        shutil.rmtree(os.path.join(v, ".obsidian")); shutil.rmtree(os.path.join(v, "Templates"))
        os.remove(os.path.join(v, "Codex.base")); os.remove(os.path.join(v, "Codex Home.md"))
        out = compile_vault(v, self.ms_root)
        self.assertTrue(out["validation"]["ok"])
        self.assertEqual(out["content_sha256"], self.good["content_sha256"])

    def test_an_accessory_is_a_design_record_and_never_a_world_entity(self):
        v = self.vault()
        note = os.path.join(v, "Accessories", "Acc · Hood.md")
        os.makedirs(os.path.dirname(note))
        with open(note, "w", encoding="utf-8") as fh:
            fh.write("---\nid: proposed.acc.hood\ncategory: accessory\nbasis: design\n---\n")
        out = compile_vault(v, self.ms_root)
        self.assertTrue(out["validation"]["ok"], out["validation"]["errors"][:5])
        rec = next(r for r in out["records"] if r["record_ref"] == "proposed.acc.hood")
        self.assertIsNone(rec["entity_id"])
        self.assertEqual(out["counts"]["object"], self.good["counts"]["object"])
        edit_prop(note, "basis", "basis: world_fact")
        self.assertTrue(any("accessory records are design" in e for e in self.errors(v)))

    def test_plugin_hidden_folder_is_not_codex_content(self):
        v = self.vault()
        d = os.path.join(v, ".some-plugin", "templates")
        os.makedirs(d)
        with open(os.path.join(d, "SKILL.md"), "w", encoding="utf-8") as fh:
            fh.write("---\nname: x\ncategory: research\n---\nplugin data\n")
        out = compile_vault(v, self.ms_root)
        self.assertTrue(out["validation"]["ok"])
        self.assertEqual(out["content_sha256"], self.good["content_sha256"])

    # --- Sheetsmith sheets (plugin optional: the compiler reads the plain note + layout JSON) ---
    SHEET = ("---\nsheet-layout: Ob-Scene Character\n{fm}---\n\n## Identity\n\n```sheet\nname: Testa\nrole: scout\n```\n\n"
             "## Vitality\n\n```sheet\ncurrent: 8\nmax: 10\n```\n\n## Body\n\n```sheet\nradius: {radius}\nheight: 1.8\n```\n\n"
             "## Actions\n\n```sheet\nmove: yes\njump: no\n```\n\n## Temperament\n\n```sheet\naggression: 9\n```\n\n"
             "## Backstory\n\nprose is not read\n")

    def _sheet_vault(self, fm="", radius="0.4"):
        v = self.vault()
        d = os.path.join(v, "Sheetsmith layouts")
        os.makedirs(d, exist_ok=True)
        shutil.copy(os.path.join(ROOT, "codex_vault", "Sheetsmith layouts", "Ob-Scene Character.sheetsmith"), d)
        with open(os.path.join(v, "Testa.md"), "w", encoding="utf-8") as fh:
            fh.write(self.SHEET.format(fm=fm, radius=radius))
        return v

    def test_sheet_note_compiles_to_engine_named_properties(self):
        out = compile_vault(self._sheet_vault(), self.ms_root)
        self.assertTrue(out["validation"]["ok"], out["validation"]["errors"])
        r = next(r for r in out["records"] if r["document_ref"]["path"] == "Testa.md")
        self.assertEqual((r["record_ref"], r["category"], r["title"]), ("proposed.char.testa", "character", "Testa"))
        p = r["properties"]
        self.assertEqual((p["stats_max_hp"], p["stats_start_hp"], p["physical_collision_radius"], p["actions"]),
                         (10, 8, 0.4, ["move"]))
        self.assertEqual(p["physical_collision_radius_basis"], "design")

    def test_sheet_and_frontmatter_cannot_both_declare_a_field(self):
        errs = self.errors(self._sheet_vault(fm="physical_collision_radius: 0.5\n"))
        self.assertTrue(any("both the sheet and frontmatter" in e for e in errs), errs)

    def test_sheet_value_must_be_a_number(self):
        errs = self.errors(self._sheet_vault(radius="wide"))
        self.assertTrue(any("'wide' is not a number" in e for e in errs), errs)

    def test_unmapped_sheet_layout_is_not_codex_content(self):
        v = self.vault()
        with open(os.path.join(v, "Goblin.md"), "w", encoding="utf-8") as fh:
            fh.write("---\nsheet-layout: Starter 5e\n---\n\n## Hit points\n\n```sheet\nmax: 12\n```\n")
        out = compile_vault(v, self.ms_root)
        self.assertTrue(out["validation"]["ok"])
        self.assertEqual(out["content_sha256"], self.good["content_sha256"])

    def test_engain_entity_refuses_out_of_range_trait(self):
        sys.path.insert(0, os.path.join(ROOT, "integration", "engain"))
        from codex_to_engain import entity_from_record
        out = compile_vault(self._sheet_vault(), self.ms_root)
        r = next(r for r in out["records"] if r["document_ref"]["path"] == "Testa.md")
        ent, refused, _ = entity_from_record(r)
        self.assertEqual((ent["radius"], ent["health"], ent["max_health"]), (0.4, 8, 10))
        self.assertNotIn("aggression", ent)
        self.assertEqual(refused, ["aggression=9: must be 0..1"])

    # --- failure detection (mutation tests) ---
    def test_stale_source_is_detected_not_transferred(self):
        root = os.path.join(self.tmp, "ms_copy_stale")
        os.makedirs(os.path.join(root, os.path.dirname(imp.CHAPTER)))
        shutil.copy(os.path.join(self.ms_root, imp.CHAPTER), os.path.join(root, imp.CHAPTER))
        shutil.copytree(os.path.join(self.ms_root, imp.BIBLE_DIR), os.path.join(root, imp.BIBLE_DIR))
        self.assertTrue(compile_vault(self.base, root)["validation"]["ok"], "unmodified copy must verify")
        with open(os.path.join(root, imp.CHAPTER), "a", encoding="utf-8") as fh:
            fh.write("\nedited\n")
        errs = self.errors(self.base, root)
        self.assertTrue(errs)
        self.assertTrue(all("evidence stale" in e for e in errs), errs[:3])

    def test_out_of_range_span(self):
        v = self.vault()
        p = os.path.join(v, "Characters", "Geralt.md")
        txt = open(p, encoding="utf-8").read()
        open(p, "w", encoding="utf-8").write(re.sub(r"#L17\b", "#L99999", txt, count=1))
        self.assertTrue(any("out_of_range" in e for e in self.errors(v)))

    def test_unresolved_link(self):
        v = self.vault()
        edit_prop(os.path.join(v, "Characters", "Geralt.md"), "faction", "faction: '[[No Such Faction]]'")
        self.assertTrue(any("unresolved link" in e for e in self.errors(v)))

    def test_world_fact_needs_evidence(self):
        v = self.vault()
        a = next(f for f in os.listdir(os.path.join(v, "Assertions")) if f.startswith("Geralt · abilities 1"))
        p = os.path.join(v, "Assertions", a)
        txt = open(p, encoding="utf-8").read()
        open(p, "w", encoding="utf-8").write(re.sub(r"(?m)^evidence:\n(?:- .*\n)+", "evidence: []\n", txt))
        self.assertTrue(any("world_fact assertion without evidence" in e for e in self.errors(v)))

    def test_entity_id_cannot_be_minted_here(self):
        v = self.vault()
        edit_prop(os.path.join(v, "Characters", "Geralt.md"), "entity_id", "entity_id: char1")
        self.assertTrue(any("minted by EngAInOS" in e for e in self.errors(v)))

    def test_game_blueprint_cannot_be_world_fact(self):
        v = self.vault()
        d = os.listdir(os.path.join(v, "Game Blueprints"))[0]
        edit_prop(os.path.join(v, "Game Blueprints", d), "basis", "basis: world_fact")
        self.assertTrue(any("never world facts" in e for e in self.errors(v)))

    def test_explore_blueprint_indexed_by_subject(self):
        v = self.vault()
        os.makedirs(os.path.join(v, "Explore Blueprints"))
        with open(os.path.join(v, "Explore Blueprints", "Mika practises.md"), "w", encoding="utf-8") as fh:
            fh.write("---\nid: test.explore.mika\ncategory: explore_blueprint\nsubject: '[[Mika]]'\n"
                     "cast:\n- '[[Geralt]]'\nbasis: design\ncanon_status: design_decision\n---\n")
        out = compile_vault(v, self.ms_root)
        self.assertNotIn("Explore Blueprints/Mika practises.md", " ".join(out["validation"]["errors"]))
        subject = next(r["properties"]["subject"] for r in out["records"] if r["record_ref"] == "test.explore.mika")
        self.assertEqual(out["views"]["explore_blueprints"][subject], ["test.explore.mika"])

    def test_explore_blueprint_needs_subject(self):
        v = self.vault()
        os.makedirs(os.path.join(v, "Explore Blueprints"))
        with open(os.path.join(v, "Explore Blueprints", "x.md"), "w", encoding="utf-8") as fh:
            fh.write("---\nid: test.explore.x\ncategory: explore_blueprint\nbasis: design\n---\n")
        self.assertTrue(any("needs a subject" in e for e in self.errors(v)))

    def test_workspace_notes_are_not_admitted(self):
        v = self.vault()
        os.makedirs(os.path.join(v, "_AI", "Test runs"))
        src = os.path.join(v, "Characters", "Geralt.md")
        text = open(src, encoding="utf-8").read().replace("id: proposed.char.geralt", "id: test.char.geralt_run", 1)
        open(os.path.join(v, "_AI", "Test runs", "Geralt run.md"), "w", encoding="utf-8").write(text)
        out = compile_vault(v, self.ms_root)
        self.assertNotIn("test.char.geralt_run", [r["record_ref"] for r in out["records"]])
        self.assertIn("_AI/Test runs/Geralt run.md", out["validation"]["not_admitted"])
        self.assertTrue(out["validation"]["ok"], out["validation"]["errors"][:3])

    # --- explore readiness ---
    def explore_vault(self, blueprint_extra="", defaults_extra=""):
        """Test vault with one explore blueprint (subject Zaron at the rocky prominence) and one defaults note."""
        v = self.vault()
        os.makedirs(os.path.join(v, "Explore Blueprints"))
        with open(os.path.join(v, "Explore Blueprints", "bp.md"), "w", encoding="utf-8") as fh:
            fh.write("---\nid: test.explore.bp\ncategory: explore_blueprint\nsubject: '[[Zaron]]'\n"
                     "place: '[[rocky prominence]]'\nbasis: design\n" + blueprint_extra + "---\n")
        with open(os.path.join(v, "Explore Blueprints", "defaults.md"), "w", encoding="utf-8") as fh:
            fh.write("---\nid: test.explore.defaults\ncategory: explore_defaults\ncamera: follow_subject\n"
                     "interaction: 'off'\nbasis: design\n" + defaults_extra + "---\n")
        for rel, slot in (("Characters/Zaron.md", "asset_model"),):
            p = os.path.join(v, rel)
            if slot + ":" not in open(p, encoding="utf-8").read():
                with open(p, encoding="utf-8") as fh:
                    t = fh.read()
                open(p, "w", encoding="utf-8").write(t.replace("\n---\n", f"\n{slot}: null\n{slot}_basis: design\n---\n", 1))
        return v

    def assign(self, v, rel, slot, value):
        edit_prop(os.path.join(v, rel), slot, f"{slot}: {value}")

    def test_explore_blocked_lists_every_missing_piece(self):
        v = self.explore_vault(blueprint_extra="cast:\n- Somebody Unrecorded\n")
        r = compile_vault(v, self.ms_root)["views"]["explore_readiness"]["test.explore.bp"]
        self.assertEqual(r["status"], "blocked")
        self.assertIn("cast Somebody Unrecorded: no Codex record", r["reasons"])
        self.assertIn("Zaron: asset_model not assigned", r["reasons"])
        self.assertTrue(any(x.endswith("asset_scene not assigned") for x in r["reasons"]))
        self.assertEqual(r["effective"], {"camera": "follow_subject", "interaction": "off"})

    def test_explore_ready_temporary_and_ready(self):
        pack = tempfile.mkdtemp(dir=self.tmp)
        for f in ("zaron.png", "prominence.tscn"):
            open(os.path.join(pack, f), "w").close()
        v = self.explore_vault(blueprint_extra="camera: fixed\n")
        self.assign(v, "Characters/Zaron.md", "asset_model", "temp:zaron.png")
        self.assign(v, "Environments/Env · rocky prominence.md", "asset_scene", "temp:prominence.tscn")
        out = compile_vault(v, self.ms_root, {"temp": pack}, {"temp"})
        self.assertTrue(out["validation"]["ok"], out["validation"]["errors"][:3])
        r = out["views"]["explore_readiness"]["test.explore.bp"]
        self.assertEqual((r["status"], r["reasons"]), ("ready_temporary", []))
        self.assertEqual(len(r["temporary_assets"]), 2)
        self.assertEqual(r["effective"]["camera"], "fixed")              # the blueprint's own value wins
        self.assertEqual(out["temporary_asset_packs"], ["temp"])
        out = compile_vault(v, self.ms_root, {"temp": pack})              # same pack, not marked temporary
        self.assertEqual(out["views"]["explore_readiness"]["test.explore.bp"]["status"], "ready")

    def test_explore_optional_slots_and_single_defaults(self):
        v = self.explore_vault(defaults_extra="optional_asset_slots:\n- asset_model\n- asset_scene\n")
        r = compile_vault(v, self.ms_root)["views"]["explore_readiness"]["test.explore.bp"]
        self.assertFalse(any("asset_model" in x or "asset_scene" in x for x in r["reasons"]), r["reasons"])
        with open(os.path.join(v, "Explore Blueprints", "defaults2.md"), "w", encoding="utf-8") as fh:
            fh.write("---\nid: test.explore.defaults2\ncategory: explore_defaults\nbasis: design\n---\n")
        self.assertTrue(any("more than one explore_defaults" in e for e in self.errors(v)))

    def test_temporary_pack_must_be_registered(self):
        with self.assertRaises(ValueError):
            compile_vault(self.vault(), self.ms_root, {}, {"temp"})

    def test_duplicate_record_id(self):
        v = self.vault()
        edit_prop(os.path.join(v, "Characters", "Mika.md"), "id", "id: proposed.char.geralt")
        self.assertTrue(any("duplicate id" in e for e in self.errors(v)))

    def test_importer_refuses_to_delete_author_notes(self):
        v = self.vault()
        open(os.path.join(v, "Characters", "Author note.md"), "w").write("---\ncategory: character\nid: author.x\n---\n")
        with self.assertRaises(SystemExit):
            imp.guard_target(v, replace=True)
        with self.assertRaises(SystemExit):
            imp.guard_target(v, replace=False)

    # --- asset references (sprite roles) ---
    def _with_sprite(self, value, basis="design"):
        v = self.vault()
        p = os.path.join(v, "Characters", "Geralt.md")
        txt = open(p, encoding="utf-8").read()
        txt = txt.replace("asset_model: null\n", f"asset_model: null\nasset_sprite_idle: {value}\nasset_sprite_idle_basis: {basis}\n", 1)
        open(p, "w", encoding="utf-8").write(txt)
        return v

    def test_asset_reference_verified_in_registered_pack(self):
        v = self._with_sprite("godot-dream:core/assets/proof_sprites/player/stand2.png")
        out = compile_vault(v, self.ms_root, {"godot-dream": GODOT_DREAM})
        self.assertTrue(out["validation"]["ok"], out["validation"]["errors"][:3])
        self.assertEqual(out["views"]["assets"]["proposed.char.geralt"]["asset_sprite_idle"],
                         "godot-dream:core/assets/proof_sprites/player/stand2.png")

    def test_asset_reference_missing_file_rejected(self):
        v = self._with_sprite("godot-dream:core/assets/proof_sprites/player/nope.png")
        errs = compile_vault(v, self.ms_root, {"godot-dream": GODOT_DREAM})["validation"]["errors"]
        self.assertTrue(any("asset not found" in e for e in errs))

    def test_asset_reference_unregistered_pack_only_warns(self):
        v = self._with_sprite("godot-dream:core/assets/proof_sprites/player/nope.png")
        out = compile_vault(v, self.ms_root)
        self.assertTrue(out["validation"]["ok"])
        self.assertTrue(any("unverified" in w for w in out["validation"]["warnings"]))

    def test_asset_reference_must_be_design_and_well_formed(self):
        errs = self.errors(self._with_sprite("godot-dream:core/assets/proof_sprites/player/stand2.png", basis="world_fact"))
        self.assertTrue(any("asset assignments are design" in e for e in errs))
        errs = self.errors(self._with_sprite("res://core/../stand2.png"))
        self.assertTrue(any("<pack>:<relative path>" in e for e in errs))

    # --- historical Godex compatibility ---
    def test_legacy_reader_on_historical_entry(self):
        recs = read_legacy(open(LEGACY_SAMPLE, encoding="utf-8").read(), LEGACY_SAMPLE)
        self.assertEqual(len(recs), 1)
        r = recs[0]
        self.assertEqual(r["record_ref"], "faction_dignitaries_001")
        self.assertEqual(r["category"], "character")
        self.assertEqual(r["properties"]["era"], "fourth_coming")          # @timeline -> era
        self.assertEqual(r["properties"]["revision"], "1.0")               # @version split
        self.assertIn("Anunnaki", r["properties"]["connected_factions"])
        self.assertIsNone(r["entity_id"])

    def test_legacy_reader_multi_entry_and_no_eval(self):
        text = ("@title: A\n@id: a\n@category: location\n@tags: [x, y]\nbody a\n"
                "@title: B\n@id: b\n@category: artifact\n@version: draft\n@payload: __import__('os').getcwd()\n")
        recs = read_legacy(text)
        self.assertEqual([r["record_ref"] for r in recs], ["a", "b"])
        self.assertEqual(recs[0]["properties"]["tags"], ["x", "y"])
        self.assertEqual(recs[1]["properties"]["status"], "draft")
        self.assertEqual(recs[1]["properties"]["payload"], "__import__('os').getcwd()")


if __name__ == "__main__":
    unittest.main()


def test_reading_copy_links_exact_names_only():
    from build.link_reading_copy import link_text
    names = {"Jin": "Jin", "The Five": "The Five", "the Applicator": "the Applicator"}
    text = "Jin and the Five waited. The Applicator noted it. Jinx and [[Jin]] stay as they are."
    out, counts = link_text(text, names)
    assert out == ("[[Jin]] and [[The Five|the Five]] waited. [[the Applicator|The Applicator]] noted it. "
                   "Jinx and [[Jin]] stay as they are.")
    assert counts == {"Jin": 1, "The Five": 1, "the Applicator": 1}


def test_subject_stubs_reuse_flag_and_create_once(tmp_path):
    from build import create_subject_stubs as cs
    v = tmp_path / "v"
    (v / "Characters").mkdir(parents=True)
    (v / "Characters" / "The Five.md").write_text("---\ncategory: character\ntitle: The Five\n---\n")
    (v / "Characters" / "Geralt.md").write_text("---\ncategory: character\ntitle: Geralt\naliases: [Ragnarok]\n---\n")
    (v / "Objects").mkdir()
    (v / "Objects" / "Dragon Mail.md").write_text("---\ncategory: object\ntitle: Dragon Mail\n---\n")
    c = tmp_path / "c.md"
    c.write_text("- group: Five\n- character: Ragnarok\n- object: Dragon Mail Armor\n- ability: Creative Fire\n"
                 "- concept: Creative Fire\n- bogus line\n")
    rep = cs.run(str(c), str(v), "ch 030")
    assert [r.split(" ->")[0] for r in rep["reused"]] == ["group: Five", "concept: Creative Fire"]
    assert "listed as concept, note says ability" in rep["reused"][1]  # same name twice: one note, types flagged
    assert len(rep["ambiguous"]) == 2 and len(rep["skipped"]) == 1  # alias, look-alike; bad line
    assert rep["created"] == ["ability: [[Creative Fire]] (Abilities/Creative Fire.md)"]
    stub = (v / "Abilities" / "Creative Fire.md").read_text()
    assert "subject_type: ability" in stub and "category" not in stub
    assert cs.run(str(c), str(v), "ch 030")["created"] == []  # a rerun creates nothing
