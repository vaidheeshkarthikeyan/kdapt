# Oracle VPD Inspector

A tiny standalone Python tool (no Docker) to connect to Oracle and list Virtual Private Database (VPD) policies.

## Setup

- Python 3.9+
- Windows PowerShell/CMD

```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

The connection details are in `config.json`. You can edit them as needed.

## Output

- Lists policies from `DBA_POLICIES` if accessible, otherwise falls back to `ALL_POLICIES`.
- Also lists column-level security from `DBA_SEC_RELEVANT_COLS` or `ALL_SEC_RELEVANT_COLS` if accessible.
