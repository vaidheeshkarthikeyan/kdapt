"""Create the Supply Chain ModelSet on KDAPT_AX2014_DB_v3 via wren-ui GraphQL.

Copies data source 1's connection (password already encrypted) with database
switched to v3, so no plaintext credential is handled. Prints no secrets.
"""
import json
import urllib.request

URL = "http://localhost:3000/api/graphql"
TARGET_DB = "KDAPT_AX2014_DB_v3"
NAME = "Supply Chain"


def gql(query, variables=None, model_set=None):
    headers = {"content-type": "application/json"}
    if model_set:
        headers["x-model-set-id"] = str(model_set)
    req = urllib.request.Request(URL, json.dumps({"query": query, "variables": variables or {}}).encode(), headers)
    with urllib.request.urlopen(req, timeout=600) as r:
        body = json.load(r)
    if body.get("errors"):
        raise RuntimeError(body["errors"])
    return body["data"]


d = gql("{ listDataSources { id displayName type connectionInfo } listModelSets { id displayName dataSourceId } }")
existing = [m for m in d["listModelSets"] if m["displayName"] == NAME]
if existing:
    raise SystemExit(f"ModelSet {NAME!r} already exists (id {existing[0]['id']})")
v3 = [x for x in d["listDataSources"] if (x["connectionInfo"] or {}).get("database") == TARGET_DB]
if v3:
    ds_id = v3[0]["id"]
else:
    src = next(x for x in d["listDataSources"] if x["id"] == 1)
    ci = {**src["connectionInfo"], "database": TARGET_DB}
    ds_id = gql("mutation($d: CreateDataSourceInput!) { createDataSource(data: $d) { id } }",
                {"d": {"displayName": "Supply Chain (AX v3)", "type": src["type"], "connectionInfo": ci}})["createDataSource"]["id"]
print("data source:", ds_id)

ms = gql("mutation($d: CreateModelSetInput!) { createModelSet(data: $d) { id displayName } }",
         {"d": {"displayName": NAME, "dataSourceId": ds_id}})["createModelSet"]
ms_id = ms["id"]
print("model set:", ms_id)

tables = gql("{ listDataSourceTables { name } }", model_set=ms_id)["listDataSourceTables"]
names = [t["name"] for t in tables]
pick = sorted(n for n in names if n.startswith("sage.") or
              (n.startswith("kdapt_plan.") and n != "kdapt_plan.planning_run"))
print(f"tables in v3: {len(names)}; selected: {len(pick)}")
gql("mutation($d: SaveTablesInput!) { saveTables(data: $d) }", {"d": {"tables": pick}}, model_set=ms_id)
print("saved tables")

recs = gql("{ autoGenerateRelation { relations { fromModelId fromColumnId toModelId toColumnId type } } }",
           model_set=ms_id)["autoGenerateRelation"]
rels = [r for m in recs for r in m["relations"]]
saved = gql("mutation($d: SaveRelationInput!) { saveRelations(data: $d) }", {"d": {"relations": rels}},
            model_set=ms_id)["saveRelations"]
print(f"relationships: suggested {len(rels)}, saved {len(saved)}")
print(json.dumps({"model_set_id": ms_id, "data_source_id": ds_id}))
