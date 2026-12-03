"""Unified Codex record model (prototype v0).

Keeps Godex's information model (title, id, category, summary, chapter, tags, connected_*, unlock_condition,
dialogue_triggers; @version split into status + revision; @timeline renamed era) and adds what the Codex
needs from Ob-Scene and the CH030 work: evidence references, basis (world fact vs design), the five scope
dimensions, and the three conceptual scene types (environment, event, display).

Three kinds of reference are kept apart:
  document reference  note path + content sha256, or a manuscript evidence span (evidence.py)
  record reference    the note's `id` (its origin id, preserved; uniqueness is checked, nothing is allocated)
  world entity id     `entity_id`, minted only by EngAInOS (Lexicon layer 4). Always null in this prototype.
"""

CATEGORIES = {"character", "location", "object", "faction", "event", "environment", "display", "assertion"}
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
    "display": ("presents", "environments"),
    "assertion": ("subject", "value_ref"),
}
