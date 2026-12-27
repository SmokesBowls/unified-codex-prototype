"""Unified Codex record model (prototype v0).

Keeps Godex's information model (title, id, category, summary, chapter, tags, connected_*, unlock_condition,
dialogue_triggers; @version split into status + revision; @timeline renamed era) and adds what the Codex
needs from Ob-Scene and the CH030 work: evidence references, basis (world fact vs design), the five scope
dimensions, the conceptual scene types (environment, event), and two kinds of blueprint (game_blueprint: game
design and progression; explore_blueprint: a choreographed, non-playable scene about one subject).

Three kinds of reference are kept apart:
  document reference  note path + content sha256, or a manuscript evidence span (evidence.py)
  record reference    the note's `id` (its origin id, preserved; uniqueness is checked, nothing is allocated)
  world entity id     `entity_id`, minted only by EngAInOS (Lexicon layer 4). Always null in this prototype.
"""

CATEGORIES = {"character", "location", "object", "faction", "event", "environment", "game_blueprint", "explore_blueprint",
              "explore_defaults", "accessory", "assertion"}
BLUEPRINTS = {"game_blueprint", "explore_blueprint"}   # design records; they share assets, never own them
# accessory: a reusable sprite set (asset only). Not an `object`: objects are things the manuscript names, and the
# reading copy links their names in the text.
ENTITY_CATEGORIES = {"character", "location", "object", "faction"}   # may later receive an EngAInOS entity id
BASIS = {"world_fact", "design", "unknown", "registry_structure"}
# world_fact          stated by the manuscript; must carry verifiable evidence
# design              a game/presentation decision (Game Bible or author); never canon by itself
# unknown             the sources are silent
# registry_structure  structure the registry author inferred (e.g. a parent level); flagged until evidenced

SCOPES = ("time_from", "time_to", "epistemic", "perspective", "branch")   # Ob-Scene T6 scope dimensions
GODEX_FIELDS = ("id", "category", "title", "summary", "chapter", "tags", "status", "revision", "era",
                "connected_characters", "connected_locations", "connected_artifacts", "connected_factions",
                "unlock_condition", "dialogue_triggers")
CONNECTED = {"character": "connected_characters", "location": "connected_locations",
             "object": "connected_artifacts", "faction": "connected_factions"}

# Properties whose values are links with a fixed meaning (used for derived views).
LINK_FIELDS = {
    "location": ("parent",),
    "object": ("held_by", "located_at", "role_of"),
    "character": ("faction", "role_of"),
    "faction": ("leader",),
    "event": ("participants", "locations", "environments", "objects_involved", "prerequisites", "consequences", "state_changes"),
    "environment": ("location", "connects_to"),
    "game_blueprint": ("presents", "environments"),
    "explore_blueprint": ("subject", "place", "environments", "cast", "props"),
    "assertion": ("subject", "value_ref"),
}


# Record admission: notes in these top-level folders are working material (AI drafts, experiment and test-run
# outputs). They stay in the vault and can be read, but never become Codex records, whatever their category.
WORKSPACE_DIRS = ("_AI",)


def admitted(path: str) -> bool:
    """Vault-relative note path -> may this note become a record?"""
    return path.replace("\\", "/").split("/", 1)[0] not in WORKSPACE_DIRS

# Fields every record carries for bookkeeping. Anything else on the explore_defaults note is a behaviour setting that
# every explore blueprint inherits unless it states the same field itself.
RECORD_META = set(GODEX_FIELDS) | {"record_origin", "basis", "canon_status", "design_evidence", "aliases", "entity_id",
                                   "codex_generated"}
