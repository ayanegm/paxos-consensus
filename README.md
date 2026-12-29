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
