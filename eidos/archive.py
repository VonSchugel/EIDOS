"""Local, transactional run ledger. Archive files belong to the local researcher."""
import datetime
import hashlib
import json
import sqlite3
import zlib
from pathlib import Path

from . import __version__
from .engine import Engine, canonical, digest
from .config import integer, require, MAX_TICKS

PERIOD = 16
SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
 run INTEGER PRIMARY KEY, parent INTEGER REFERENCES runs, start INTEGER NOT NULL,
 tick INTEGER NOT NULL, created TEXT, seed INTEGER, version TEXT, source TEXT,
 config TEXT, changes TEXT);
CREATE TABLE IF NOT EXISTS frames (
 run INTEGER REFERENCES runs, tick INTEGER, events TEXT, metrics TEXT,
 snapshot BLOB, checksum TEXT, PRIMARY KEY (run,tick));
CREATE TABLE IF NOT EXISTS studies (
 id INTEGER PRIMARY KEY, code TEXT, seed INTEGER, created TEXT, result TEXT);
CREATE TABLE IF NOT EXISTS genealogy (
 run INTEGER REFERENCES runs, tick INTEGER, events TEXT, PRIMARY KEY (run,tick));
"""


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def fingerprint():
    h = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob("*.py")):
        h.update(path.name.encode())
        h.update(path.read_text(encoding="utf-8").encode())
    return h.hexdigest()


def checked(row):
    if row is None:
        raise ValueError("Record does not exist")
    return row


class Archive:
    def __init__(self, filename):
        self.db = sqlite3.connect(filename, timeout=5, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA max_page_count=262144")
        self.db.executescript(SCHEMA)
        self.source = fingerprint()

    def close(self):
        self.db.close()

    def get(self, run):
        integer(run, "run", 1, 2**63-1)
        row = checked(self.db.execute("SELECT * FROM runs WHERE run=?", (run,)).fetchone())
        require(row["version"] in ("0.1.0", __version__), "This archive needs EIDOS " + row["version"])
        return row

    def _frame(self, run, engine, force=False):
        blob = checksum = None
        if force or engine.tick % PERIOD == 0:
            raw = canonical(engine.snapshot()).encode()
            blob, checksum = zlib.compress(raw, 1), hashlib.sha256(raw).hexdigest()
        self.db.execute("INSERT INTO frames VALUES (?,?,?,?,?,?)",
                        (run, engine.tick, canonical(engine.events),
                         canonical(engine.metrics()), blob, checksum))
        links = [e for e in engine.events if e["type"] in ("birth", "death", "evolutionary", "migration")]
        if links:
            self.db.execute("INSERT INTO genealogy VALUES (?,?,?)", (run, engine.tick, canonical(links)))

    def _insert(self, engine, parent, changes):
        with self.db:
            cur = self.db.execute("""INSERT INTO runs
                (parent,start,tick,created,seed,version,source,config,changes)
                VALUES (?,?,?,?,?,?,?,?,?)""",
                (parent, engine.tick, engine.tick, stamp(), engine.config["seed"], __version__,
                 self.source, canonical(engine.config), canonical(changes)))
            self._frame(cur.lastrowid, engine, True)
            return cur.lastrowid

    def new(self, config):
        return self._insert(Engine(config), None, {})

    def branch(self, run, tick, changes):
        engine = self.read(run, tick)
        engine.intervene(changes)
        return self._insert(engine, run, changes)

    def _check(self, engine, row):
        require(engine.tick == row["tick"] and canonical(engine.events) == row["events"]
                and canonical(engine.metrics()) == row["metrics"],
                f"Replay divergence at tick {engine.tick}")
        if row["snapshot"] is not None:
            require(digest(engine.snapshot()) == row["checksum"] and
                    hashlib.sha256(zlib.decompress(row["snapshot"])).hexdigest() == row["checksum"],
                    f"Checkpoint divergence at tick {engine.tick}")

    def read(self, run, tick=None):
        record = self.get(run)
        tick = record["tick"] if tick is None else integer(tick, "tick", record["start"], record["tick"])
        row = checked(self.db.execute("""SELECT * FROM frames WHERE run=? AND tick<=?
                            AND snapshot IS NOT NULL ORDER BY tick DESC LIMIT 1""", (run, tick)).fetchone())
        raw = zlib.decompress(row["snapshot"])
        require(hashlib.sha256(raw).hexdigest() == row["checksum"], "Invalid checkpoint")
        engine = Engine.restore(json.loads(raw))
        engine.events = json.loads(row["events"])
        for frame in self.db.execute("SELECT * FROM frames WHERE run=? AND tick>? AND tick<=? ORDER BY tick",
                                     (run, engine.tick, tick)):
            engine.step()
            self._check(engine, frame)
        require(engine.tick == tick, "Incomplete timeline")
        return engine

    def advance(self, run, count, expected=None):
        integer(count, "count", 1, MAX_TICKS)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            record = self.get(run)
            if expected is not None:
                require(integer(expected, "tick") == record["tick"], "Stale or historical frame. Reload or branch first.")
            require(record["tick"] + count <= MAX_TICKS, "Requested advance exceeds tick quota")
            engine = self.read(run)
            if engine.tick != record["start"] and engine.tick % PERIOD:
                self.db.execute("UPDATE frames SET snapshot=NULL,checksum=NULL WHERE run=? AND tick=?",
                                (run, engine.tick))
            for i in range(count):
                engine.step()
                self._frame(run, engine, force=(i == count-1))
            self.db.execute("UPDATE runs SET tick=? WHERE run=?", (engine.tick, run))
        return engine

    def verify(self, run):
        """Re-execute all steps from initial conditions, without loading child snapshots."""
        row = self.get(run)
        if row["parent"] is None:
            engine = Engine(json.loads(row["config"]))
        else:
            engine = self.read(row["parent"], row["start"])
            engine.intervene(json.loads(row["changes"]))
        require(canonical(engine.config) == row["config"], "Spec mismatch")
        count = 0
        for frame in self.db.execute("SELECT * FROM frames WHERE run=? ORDER BY tick", (run,)):
            if count:
                engine.step()
            self._check(engine, frame)
            count += 1
        require(engine.tick == row["tick"] and count == row["tick"]-row["start"]+1, "Incomplete ledger")
        return dict(run=run, verified_frames=count, state_sha256=digest(engine.snapshot()),
                    source_matches=row["source"] == self.source)

    def lineage(self, run, tick):
        rows = self.db.execute("""SELECT events FROM genealogy WHERE run=? AND tick<=?
                              ORDER BY tick DESC LIMIT 256""", (run, tick))
        out = []
        for row in rows:
            out[:0] = json.loads(row[0])
            if len(out) >= 256:
                break
        return out[-256:]

    def view(self, run, tick=None, engine=None):
        row = self.get(run)
        if engine is None:
            engine = self.read(run, tick)
        frames = self.db.execute("""SELECT metrics, events FROM frames WHERE run=? AND tick<=?
                                    ORDER BY tick DESC LIMIT 256""", (run, engine.tick)).fetchall()
        history = [json.loads(f["metrics"]) for f in reversed(frames)]
        recent = []
        for f in frames:
            recent[:0] = json.loads(f["events"])
            if len(recent) >= 120:
                break
        return dict(engine.public(), run=run, start=row["start"], head=row["tick"],
                    parent=row["parent"], changes=json.loads(row["changes"]), history=history,
                    events=recent[-120:], lineage=self.lineage(run, engine.tick),
                    version=row["version"], source_matches=row["source"] == self.source)

    def study(self, result):
        record = dict(result, created=stamp(), source=self.source, eidos=__version__)
        with self.db:
            saved = self.db.execute("INSERT INTO studies(code,seed,created,result) VALUES(?,?,?,?)",
                (record["code"], record["seed"], record["created"], canonical(record)))
        return dict(record, id=saved.lastrowid)

    def study_by_id(self, sid):
        integer(sid, "study ID", 1, 2**63-1)
        row = checked(self.db.execute("SELECT result FROM studies WHERE id=?", (sid,)).fetchone())
        return dict(json.loads(row[0]), id=sid)

    def summarize_studies(self, ids):
        from .measure import summarize
        require(type(ids) is list and 2 <= len(ids) <= 128, "Choose 2 to 128 study records")
        rows = [self.study_by_id(sid) for sid in ids]
        signatures = {(r["code"], r["version"], r["source"]) for r in rows}
        require(len(signatures) == 1, "Choose one protocol and source revision")
        seeds = [r["seed"] for r in rows]
        require(len(set(seeds)) == len(seeds), "Use distinct seeds. Repeated runs are not independent.")
        measurements = [{k:v for k,v in r.items() if k not in ("id","source","created","eidos")}
                        for r in rows]
        return dict(summarize(measurements), code=rows[0]["code"], title=rows[0]["title"],
                    seeds=seeds, ids=ids, source=rows[0]["source"])

    def listing(self, code=None, offset=0):
        integer(offset, "offset", 0, 2**31-1)
        runs = self.db.execute("""SELECT run,parent,start,tick,seed,created,version FROM runs
                                  ORDER BY run DESC LIMIT 100""")
        studies = self.db.execute("""SELECT id,result FROM studies WHERE (? IS NULL OR code=?)
                                  ORDER BY id DESC LIMIT 51 OFFSET ?""", (code, code, offset)).fetchall()
        return dict(runs=[dict(r) for r in runs],
                    has_more=len(studies)>50, offset=offset,
                    studies=[dict({k: v for k, v in json.loads(s["result"]).items() if k != "details"},
                                  id=s["id"]) for s in studies[:50]])

    def export(self, run, out):
        row = self.get(run)
        header = dict(record="run", **dict(row))
        initial = self.read(run, row["start"])
        header["initial_worlds"] = {wid: {"law": w["law"], "noise": w["noise"]}
                                    for wid, w in initial.worlds.items()}
        for field in ("config", "changes"):
            header[field] = json.loads(header[field])
        out.write(canonical(header) + "\n")
        for frame in self.db.execute("SELECT * FROM frames WHERE run=? ORDER BY tick", (run,)):
            out.write(canonical(dict(record="frame", tick=frame["tick"], checksum=frame["checksum"],
                                     events=json.loads(frame["events"]), metrics=json.loads(frame["metrics"]))) + "\n")
