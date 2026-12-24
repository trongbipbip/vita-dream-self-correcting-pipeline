import json, sqlite3
from contextlib import contextmanager
from app.config import DB_PATH
@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    c=sqlite3.connect(DB_PATH, timeout=20); c.row_factory=sqlite3.Row; c.execute("PRAGMA foreign_keys=ON")
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback(); raise
    finally:c.close()
def init_db():
    with connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS runs(run_id TEXT PRIMARY KEY,test_id TEXT NOT NULL,state TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,original_path TEXT,original_asset_id TEXT,original_request_id TEXT,correction_prompt TEXT,attempt_count INTEGER NOT NULL DEFAULT 0,human_review_status TEXT,final_status TEXT);
        CREATE TABLE IF NOT EXISTS evaluations(id INTEGER PRIMARY KEY AUTOINCREMENT,run_id TEXT NOT NULL,attempt INTEGER NOT NULL,image_path TEXT NOT NULL,status TEXT NOT NULL,result_json TEXT NOT NULL,created_at TEXT NOT NULL,FOREIGN KEY(run_id) REFERENCES runs(run_id));
        CREATE TABLE IF NOT EXISTS corrections(id INTEGER PRIMARY KEY AUTOINCREMENT,run_id TEXT NOT NULL,attempt INTEGER NOT NULL,prompt TEXT NOT NULL,created_at TEXT NOT NULL,corrected_path TEXT,new_asset_id TEXT,new_request_id TEXT,corrected_at TEXT,FOREIGN KEY(run_id) REFERENCES runs(run_id));
        CREATE INDEX IF NOT EXISTS idx_runs_test ON runs(test_id); CREATE INDEX IF NOT EXISTS idx_eval_run ON evaluations(run_id);
        """)
        cols={r[1] for r in c.execute("PRAGMA table_info(corrections)")}
        if "corrected_at" not in cols:c.execute("ALTER TABLE corrections ADD COLUMN corrected_at TEXT")
def json_dump(obj): return json.dumps(obj,ensure_ascii=False,default=str)
