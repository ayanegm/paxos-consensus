import asyncio
import json
import os
from typing import Optional

from fastapi import FastAPI, HTTPException
import httpx
from pydantic import BaseModel

app = FastAPI()

STATE_FILE = os.getenv("STATE_FILE", "/data/state.json")


class Proposal(BaseModel):
    proposal_id: int
    value: Optional[str] = None


def load_state() -> dict:
    default_state = {
        "promised_id": -1,
        "accepted_id": -1,
        "accepted_value": None,
    }
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return {**default_state, **data}
        except (OSError, json.JSONDecodeError):
            return default_state
    return default_state


def save_state(state: dict) -> None:
    parent = os.path.dirname(STATE_FILE)
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp_file = f"{STATE_FILE}.tmp"
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(state, f)
    os.replace(tmp_file, STATE_FILE)


db = load_state()

raw_nodes = os.getenv(
    "ALL_NODES", "http://node1:5000,http://node2:5000,http://node3:5000"
)
ALL_NODES = [
    n.strip() if n.strip().startswith("http") else f"http://{n.strip()}"
    for n in raw_nodes.split(",")
    if n.strip()
]
QUORUM = (len(ALL_NODES) // 2) + 1


@app.post("/prepare")
async def handle_prepare(item: Proposal):
    if item.proposal_id > db["promised_id"]:
        db["promised_id"] = item.proposal_id
        save_state(db)
        return {
            "status": "promise",
            "prev_id": db["accepted_id"],
            "prev_value": db["accepted_value"],
        }
    return {"status": "rejected", "reason": "ID too low"}


@app.post("/accept")
async def handle_accept(item: Proposal):
    if item.proposal_id >= db["promised_id"]:
        db["promised_id"] = item.proposal_id
        db["accepted_id"] = item.proposal_id
        if item.value is not None:
            db["accepted_value"] = item.value
        save_state(db)
        return {"status": "accepted"}
    return {"status": "rejected"}


@app.post("/propose-to-others")
async def start_proposing(val: str, p_id: int):
    if not ALL_NODES:
        raise HTTPException(status_code=500, detail="ALL_NODES is empty")

    promises = []
    async with httpx.AsyncClient(timeout=3.0) as client:
        prepare_tasks = [
            client.post(f"{node}/prepare", json={"proposal_id": p_id})
            for node in ALL_NODES
        ]
        prepare_responses = await asyncio.gather(
            *prepare_tasks, return_exceptions=True
        )

        for node, resp in zip(ALL_NODES, prepare_responses):
            if isinstance(resp, Exception) or resp.status_code != 200:
                continue
            data = resp.json()
            if data.get("status") == "promise":
                promises.append((node, data))

        if len(promises) < QUORUM:
            return {
                "consensus_reached": False,
                "phase": "prepare",
                "promises": len(promises),
                "quorum_required": QUORUM,
            }

        highest_prev_id = -1
        chosen_value = val
        for _, data in promises:
            prev_id = data.get("prev_id", -1)
            prev_value = data.get("prev_value")
            if prev_value is not None and prev_id > highest_prev_id:
                highest_prev_id = prev_id
                chosen_value = prev_value

        accept_tasks = [
            client.post(
                f"{node}/accept",
                json={"proposal_id": p_id, "value": chosen_value},
            )
            for node in ALL_NODES
        ]
        accept_responses = await asyncio.gather(
            *accept_tasks, return_exceptions=True
        )

        accepted_count = 0
        for resp in accept_responses:
            if not isinstance(resp, Exception) and resp.status_code == 200:
                if resp.json().get("status") == "accepted":
                    accepted_count += 1

        return {
            "consensus_reached": accepted_count >= QUORUM,
            "proposal_id": p_id,
            "value": chosen_value,
            "promises": len(promises),
            "accepted": accepted_count,
            "quorum_required": QUORUM,
        }


@app.get("/status")
async def get_status():
    return {"node_memory": db}