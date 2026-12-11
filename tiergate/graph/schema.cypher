// Tiergate - graph schema for AuraDB.

CREATE CONSTRAINT vol_id   IF NOT EXISTS FOR (v:Volume)          REQUIRE v.id IS UNIQUE;
CREATE CONSTRAINT wl_id    IF NOT EXISTS FOR (w:Workload)        REQUIRE w.id IS UNIQUE;
CREATE CONSTRAINT arr_id   IF NOT EXISTS FOR (a:Array)          REQUIRE a.id IS UNIQUE;
CREATE CONSTRAINT pool_id  IF NOT EXISTS FOR (p:Pool)           REQUIRE p.id IS UNIQUE;
CREATE CONSTRAINT app_id   IF NOT EXISTS FOR (a:Application)    REQUIRE a.id IS UNIQUE;
CREATE CONSTRAINT bs_id    IF NOT EXISTS FOR (b:BusinessService) REQUIRE b.id IS UNIQUE;
CREATE CONSTRAINT site_id  IF NOT EXISTS FOR (s:Site)           REQUIRE s.id IS UNIQUE;
CREATE CONSTRAINT snap_id  IF NOT EXISTS FOR (s:Snapshot)       REQUIRE s.id IS UNIQUE;
CREATE CONSTRAINT pol_id   IF NOT EXISTS FOR (p:Policy)         REQUIRE p.id IS UNIQUE;

CREATE INDEX vol_tier IF NOT EXISTS FOR (v:Volume) ON (v.tier);
CREATE INDEX vol_sens IF NOT EXISTS FOR (v:Volume) ON (v.sensitivity);
CREATE INDEX wl_doc   IF NOT EXISTS FOR (w:Workload) ON (w.documented);
