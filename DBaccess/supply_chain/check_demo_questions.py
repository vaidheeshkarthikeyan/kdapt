"""Ask the Supply Chain ModelSet the client's questions; show SQL + first rows."""
import json
import time
import urllib.request

import sys

URL = "http://localhost:3000/api/graphql"
MS = int(sys.argv[1]) if len(sys.argv) > 1 else 5


def gql(query, variables=None):
    req = urllib.request.Request(URL, json.dumps({"query": query, "variables": variables or {}}).encode(),
                                 {"content-type": "application/json", "x-model-set-id": str(MS)})
    with urllib.request.urlopen(req, timeout=300) as r:
        body = json.load(r)
    if body.get("errors"):
        raise RuntimeError(body["errors"][0].get("message"))
    return body["data"]


QUESTIONS = [
    "Which Christmas products are going to stock out within the next 3 weeks?",
    "What do we need to order right now, and from which factory?",
    "Compare stock on hand, in transit and on order for Kitchenware",
    "Which factories are best for SKU KIT-0012 and how do they score?",
    "Weeks of supply by product group",
    "Total forecast demand for the next 8 weeks by week",
    "Which factory is getting worse at delivering on time?",
]

for q in QUESTIONS:
    t0 = time.time()
    try:
        task = gql("mutation($d: AskingTaskInput!) { createAskingTask(data: $d) { id } }", {"d": {"question": q}})
        tid = task["createAskingTask"]["id"]
        status = None
        for _ in range(90):
            r = gql("query($t: String!) { askingTask(taskId: $t) { status type error { message } candidates { type sql } } }",
                    {"t": tid})["askingTask"] or {}
            status = r.get("status")
            if status in ("FINISHED", "FAILED", "STOPPED"):
                break
            time.sleep(2)
        if status != "FINISHED" or not r["candidates"]:
            print(f"\nQ: {q}\n  -> {status} {r.get('type')} {r.get('error')}")
            continue
        cand = r["candidates"][0]
        rows = gql("mutation($d: PreviewSQLDataInput!) { previewSql(data: $d) }",
                   {"d": {"sql": cand["sql"], "limit": 3}})["previewSql"]
        cols = [c["name"] for c in rows["columns"]]
        print(f"\nQ: {q}  [{cand['type']}, {time.time() - t0:.0f}s]")
        print("  SQL:", " ".join(cand["sql"].split())[:300])
        print("  cols:", cols[:8])
        for row in rows["data"][:3]:
            print("   ", [str(v)[:28] for v in row[:8]])
    except Exception as e:  # keep going through the list
        print(f"\nQ: {q}\n  -> ERROR {e}")
