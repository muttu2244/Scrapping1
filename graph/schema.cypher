// Ghostkey — graph schema for AuraDB.
// Run this before loading. Idempotent.
//
// The evidence property on every relationship is not optional: it is what makes
// a finding arguable in a meeting. `scripts/load_graph.py` refuses to write an
// edge without one.

CREATE CONSTRAINT ident_id IF NOT EXISTS FOR (i:Identity)   REQUIRE i.id IS UNIQUE;
CREATE CONSTRAINT role_id  IF NOT EXISTS FOR (r:Role)       REQUIRE r.id IS UNIQUE;
CREATE CONSTRAINT perm_id  IF NOT EXISTS FOR (p:Permission) REQUIRE p.id IS UNIQUE;
CREATE CONSTRAINT res_id   IF NOT EXISTS FOR (r:Resource)   REQUIRE r.id IS UNIQUE;
CREATE CONSTRAINT tool_id  IF NOT EXISTS FOR (t:Tool)       REQUIRE t.id IS UNIQUE;
CREATE CONSTRAINT team_id  IF NOT EXISTS FOR (t:Team)       REQUIRE t.id IS UNIQUE;
CREATE CONSTRAINT policy_id IF NOT EXISTS FOR (p:Policy)    REQUIRE p.id IS UNIQUE;

CREATE INDEX res_sensitivity IF NOT EXISTS FOR (r:Resource) ON (r.sensitivity);
CREATE INDEX ident_kind      IF NOT EXISTS FOR (i:Identity) ON (i.kind);
CREATE INDEX ident_last_used IF NOT EXISTS FOR (i:Identity) ON (i.last_used);

// Full-text index for the "who owns this token" question, which is asked in
// every single audit and answered badly by every single spreadsheet.
CREATE FULLTEXT INDEX identity_search IF NOT EXISTS
FOR (i:Identity) ON EACH [i.id, i.name, i.owner];
