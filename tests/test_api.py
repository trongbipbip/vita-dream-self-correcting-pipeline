from fastapi.testclient import TestClient
import app.database as database
from app.main import app

def test_api_health_and_dataset(tmp_path,monkeypatch):
    monkeypatch.setattr(database,"DB_PATH",tmp_path/"api.sqlite")
    with TestClient(app) as client:
        health=client.get("/health");cases=client.get("/cases");benchmark=client.get("/benchmark")
    assert health.status_code==200 and health.json()["dream_mcp_direct"]=="inactive"
    assert cases.status_code==200 and len(cases.json())==18
    assert benchmark.status_code==200 and benchmark.json()["total_runs"]==0

def test_human_review_approval_is_explicit(tmp_path,monkeypatch):
    from datetime import datetime,timezone
    monkeypatch.setattr(database,"DB_PATH",tmp_path/"review.sqlite")
    with TestClient(app) as client:
        with database.connect() as c:
            c.execute("INSERT INTO runs(run_id,test_id,state,created_at,updated_at) VALUES(?,?,?,?,?)",("review-run","T01_V1","HUMAN_REVIEW",datetime.now(timezone.utc).isoformat(),datetime.now(timezone.utc).isoformat()))
        response=client.post("/runs/review-run/review",json={"decision":"approved"})
        assert response.status_code==200 and response.json()["human_review_status"]=="approved"
        assert response.json()["final_status"]=="PASS"
