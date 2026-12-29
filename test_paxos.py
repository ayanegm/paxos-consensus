import importlib
import sys
from fastapi.testclient import TestClient


def load_fresh_node(tmp_path, monkeypatch):
    state_path = tmp_path / "state.json"
    monkeypatch.setenv("STATE_FILE", str(state_path))
    monkeypatch.setenv("ALL_NODES", "http://testnode:5000")
    sys.modules.pop("node", None)
    module = importlib.import_module("node")
    return module, TestClient(module.app)


def test_prepare_and_accept_flow(tmp_path, monkeypatch):
    _, client = load_fresh_node(tmp_path, monkeypatch)

    r1 = client.post("/prepare", json={"proposal_id": 3})
    assert r1.status_code == 200
    assert r1.json()["status"] == "promise"

    r_low = client.post("/prepare", json={"proposal_id": 2})
    assert r_low.json()["status"] == "rejected"

    r_acc = client.post("/accept", json={"proposal_id": 3, "value": "cat"})
    assert r_acc.json()["status"] == "accepted"

    status = client.get("/status").json()["node_memory"]
    assert status["accepted_value"] == "cat"


def test_persistence_across_reload(tmp_path, monkeypatch):
    _, client1 = load_fresh_node(tmp_path, monkeypatch)
    client1.post("/accept", json={"proposal_id": 5, "value": "dog"})

    _, client2 = load_fresh_node(tmp_path, monkeypatch)
    status = client2.get("/status").json()["node_memory"]
    assert status == {
        "promised_id": 5,
        "accepted_id": 5,
        "accepted_value": "dog",
    }