# Standalone demos

Applications in this directory are isolated demonstrations. They are not
imported by the CampusAgent API, do not share its database, and do not
participate in its scene state machine.

## Consensus LangGraph demo

The source under `consensus-langgraph/` is copied unchanged from the supplied
demo archive. It runs as a separate FastAPI application on port `8788`.

Initial setup:

```bash
cd demos/consensus-langgraph
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Start it from the repository root:

```bash
bash scripts/start-consensus-demo.sh
```

CampusAgent links to the demo through
`NEXT_PUBLIC_CONSENSUS_DEMO_URL`. It does not proxy or call the demo API.
