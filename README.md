# Paxos Consensus Cluster

A 3-node distributed consensus cluster implementing single-decree **Paxos** from scratch using Python, FastAPI, `httpx`, `asyncio`, and Docker Compose. Each node acts as both a **Proposer** and an **Acceptor**, broadcasts Prepare/Accept RPCs concurrently, enforces a majority quorum, and persists its state to disk via Docker volumes.

## Architecture

Each node exposes HTTP endpoints and communicates with all peers over an internal Docker network:

```text
                ┌──────────────────────────┐
                │   Client (curl / PS)     │
                └────────────┬─────────────┘
                             │ POST /propose-to-others?val=cat&p_id=5
                             ▼
┌──────────────────────────────────────────────────────────┐
│                 Docker Network (paxos_default)           │
│                                                          │
│   ┌──────────────┐   ┌──────────────┐   ┌──────────────┐ │
│   │    node1     │◄─►│    node2     │◄─►│    node3     │ │
│   │ :5001 -> 5000│   │ :5002 -> 5000│   │ :5003 -> 5000│ │
│   └──────┬───────┘   └──────┬───────┘   └──────┬───────┘ │
│          │                  │                  │         │
│   [node1_data]       [node2_data]       [node3_data]     │
│   /data/state.json   /data/state.json   /data/state.json │
└──────────────────────────────────────────────────────────┘
```

## Key Features

* **Two-Phase Paxos Protocol:**
  * **Phase 1 (Prepare/Promise):** Nodes promise not to accept proposals with an ID lower than `promised_id` and return any previously accepted `(prev_id, prev_value)`.
  * **Phase 2 (Accept/Accepted):** Nodes accept proposals with `proposal_id >= promised_id`. If a promise contained a previously accepted value, the proposer adopts the value associated with the highest `prev_id` to preserve safety.
* **Concurrent RPCs:** Broadcasts `/prepare` and `/accept` requests in parallel using `asyncio.gather` and `httpx.AsyncClient`.
* **Majority Quorum:** Requires $\lfloor N/2 \rfloor + 1$ nodes (2 out of 3) to reach consensus, allowing the cluster to tolerate 1 node failure.
* **Crash Recovery / Persistence:** Atomically writes `promised_id`, `accepted_id`, and `accepted_value` to `/data/state.json` backed by Docker volumes so restarted nodes retain their state.
* **Automated Tests:** Includes `pytest` tests verifying the Prepare/Accept flow and state persistence across module reloads.

## Project Structure

```text
.
├── node.py              # FastAPI server implementing Paxos Proposer & Acceptor
├── docker-compose.yml   # 3-node cluster setup with persistent Docker volumes
├── Dockerfile           # Container image definition
├── test_paxos.py        # pytest unit tests
└── .gitignore           # Excludes caches and virtual environments
```

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/propose-to-others?val=<value>&p_id=<id>` | Initiates Phase 1 and Phase 2 across all nodes in the cluster. |
| `POST` | `/prepare` | Internal endpoint accepting `{ "proposal_id": int }`. Returns `promise` or `rejected`. |
| `POST` | `/accept` | Internal endpoint accepting `{ "proposal_id": int, "value": str }`. Returns `accepted` or `rejected`. |
| `GET` | `/status` | Returns the node's current persisted memory (`promised_id`, `accepted_id`, `accepted_value`). |

## Getting Started

### Prerequisites
* Docker & Docker Compose
* Python 3 (optional, for running `pytest` locally)

### Start the Cluster
```bash
docker compose up --build -d
```

## Verification & Demo (PowerShell)

### 1. Reach Consensus on a Value
```powershell
Invoke-RestMethod -Method Post "http://localhost:5001/propose-to-others?val=cat&p_id=5"
```
Expected result: `consensus_reached: True`, `value: cat`, `promises: 3`, `accepted: 3`, `quorum_required: 2`.

### 2. Reject a Lower Proposal ID
```powershell
Invoke-RestMethod -Method Post "http://localhost:5002/propose-to-others?val=mouse&p_id=2"
```
Expected result: `consensus_reached: False` in the `prepare` phase because all nodes already promised ID `5`.

### 3. Fault Tolerance & Safety Under Node Outage
Stop `node3` and propose a new value (`dog`) with a higher ID (`6`):
```powershell
docker stop node3
Invoke-RestMethod -Method Post "http://localhost:5001/propose-to-others?val=dog&p_id=6"
Invoke-RestMethod "http://localhost:5001/status"
Invoke-RestMethod "http://localhost:5002/status"
```
Expected result: Consensus is still reached with `2/3` nodes (`quorum_required: 2`), and the surviving nodes preserve **`cat`** instead of overwriting it with `dog` (demonstrating Paxos safety).

### 4. Persistence Across Restart
Restart `node3` and verify it remembers its state from `/data/state.json`:
```powershell
docker restart node3
Start-Sleep -Seconds 2
Invoke-RestMethod "http://localhost:5003/status"
```
Expected result: `node3` retains its previously persisted state.

## Running Tests

```bash
pip install pytest httpx
python -m pytest -q
```

## Cleanup

To stop the containers while keeping saved state:
```bash
docker compose down
```

To stop the containers and delete all persisted volumes:
```bash
docker compose down -v
```
