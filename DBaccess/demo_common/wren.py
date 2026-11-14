"""Authenticated wren-ui GraphQL client for setting up the demo ModelSets.

wren-ui runs with AUTH_REQUIRED=true, so every call carries a Bearer token
from the `login` mutation, and every ModelSet-scoped call carries
x-model-set-id (without it writes land in the user's last active ModelSet).

Login: KDAPT_ADMIN_EMAIL / KDAPT_ADMIN_PASSWORD, falling back to the
bootstrap admin in docker/.env (KDAPT_AUTH_BOOTSTRAP_ADMIN_*).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import time
import urllib.error
import urllib.request

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from demo_common.env import setting


def encrypt_secret(prop: str, value: str) -> str:
    """Encrypt one connection property exactly like wren-ui's Encryptor.

    wren-ui/src/apollo/server/utils/encryptor.ts: PBKDF2-SHA512 (1000
    iterations, 32-byte key) over ENCRYPTION_PASSWORD/SALT, AES-256-CBC with
    a random IV, output "<iv b64>:<ciphertext b64>" of JSON {prop: value}
    (dataSource.ts encryptConnectionInfo). createDataSource stores
    connectionInfo as given, so the caller must encrypt.
    """
    password = setting("ENCRYPTION_PASSWORD", "sementic")
    salt = setting("ENCRYPTION_SALT", "layer")
    key = hashlib.pbkdf2_hmac("sha512", password.encode(), salt.encode(), 1000, 32)
    iv = os.urandom(16)
    padder = padding.PKCS7(128).padder()
    plaintext = json.dumps({prop: value}, separators=(",", ":")).encode()
    data = padder.update(plaintext) + padder.finalize()
    enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    ciphertext = enc.update(data) + enc.finalize()
    return base64.b64encode(iv).decode() + ":" + base64.b64encode(ciphertext).decode()


class WrenError(RuntimeError):
    pass


class WrenClient:
    def __init__(self, url: str | None = None):
        self.url = (url or setting("WREN_UI_URL", "http://localhost:3000")).rstrip("/") + "/api/graphql"
        self.token: str | None = None
        self.model_set: int | None = None

    # ── transport ────────────────────────────────────────────────────────
    def _post(self, query: str, variables: dict | None, timeout: int, model_set: int | None) -> dict:
        headers = {"content-type": "application/json"}
        if self.token:
            headers["authorization"] = f"Bearer {self.token}"
        ms = model_set if model_set is not None else self.model_set
        if ms is not None:
            headers["x-model-set-id"] = str(ms)
        body = json.dumps({"query": query, "variables": variables or {}}).encode()
        req = urllib.request.Request(self.url, body, headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = json.load(resp)
        except urllib.error.HTTPError as exc:
            raise WrenError(f"HTTP {exc.code}: {exc.read()[:300]!r}") from exc
        if payload.get("errors"):
            msgs = "; ".join(e.get("message", str(e)) for e in payload["errors"])
            raise WrenError(msgs)
        return payload["data"]

    def gql(self, query: str, variables: dict | None = None, *, timeout: int = 600,
            model_set: int | None = None) -> dict:
        if self.token is None:
            self.login()
        return self._post(query, variables, timeout, model_set)

    def login(self) -> None:
        email = setting("KDAPT_ADMIN_EMAIL") or setting("KDAPT_AUTH_BOOTSTRAP_ADMIN_EMAIL")
        password = setting("KDAPT_ADMIN_PASSWORD") or setting("KDAPT_AUTH_BOOTSTRAP_ADMIN_PASSWORD")
        if not email or not password:
            raise SystemExit("Set KDAPT_ADMIN_EMAIL and KDAPT_ADMIN_PASSWORD to sign in to wren-ui")
        data = self._post(
            "mutation($d: AuthLoginInput!) { login(data: $d) { accessToken } }",
            {"d": {"email": email, "password": password}}, 60, None,
        )
        self.token = data["login"]["accessToken"]

    def use(self, model_set_id: int) -> "WrenClient":
        self.model_set = model_set_id
        return self

    # ── data source / ModelSet ──────────────────────────────────────────
    def ensure_data_source(self, display_name: str, *, host: str, port: int, database: str,
                           user: str, password: str) -> int:
        sources = self.gql("{ listDataSources { id displayName type connectionInfo } }")["listDataSources"]
        for src in sources:
            ci = src.get("connectionInfo") or {}
            if src["displayName"] == display_name or (
                ci.get("host") == host and ci.get("database") == database and ci.get("user") == user
            ):
                return int(src["id"])
        ci = {
            "host": host, "port": port, "database": database, "user": user,
            "password": encrypt_secret("password", password), "ssl": False,
        }
        created = self.gql(
            "mutation($d: CreateDataSourceInput!) { createDataSource(data: $d) { id } }",
            {"d": {"displayName": display_name, "type": "POSTGRES", "connectionInfo": ci}},
        )
        return int(created["createDataSource"]["id"])

    def find_model_set(self, display_name: str) -> int | None:
        for ms in self.gql("{ listModelSets { id displayName } }")["listModelSets"]:
            if ms["displayName"] == display_name:
                return int(ms["id"])
        return None

    def create_model_set(self, display_name: str, data_source_id: int) -> int:
        ms = self.gql(
            "mutation($d: CreateModelSetInput!) { createModelSet(data: $d) { id } }",
            {"d": {"displayName": display_name, "dataSourceId": data_source_id}},
        )
        return int(ms["createModelSet"]["id"])

    def delete_model_set(self, model_set_id: int) -> None:
        self.gql("mutation($w: ModelSetWhereInput!) { deleteModelSet(where: $w) }",
                 {"w": {"id": model_set_id}})

    def save_tables(self, schemas: list[str], exclude: set[str] = frozenset()) -> list[str]:
        tables = self.gql("{ listDataSourceTables { name } }")["listDataSourceTables"]
        pick = sorted(
            t["name"] for t in tables
            if t["name"].split(".", 1)[0] in schemas and t["name"] not in exclude
        )
        if not pick:
            raise WrenError(f"No tables found in schemas {schemas}")
        self.gql("mutation($d: SaveTablesInput!) { saveTables(data: $d) }", {"d": {"tables": pick}})
        return pick

    def save_relations(self) -> int:
        recs = self.gql(
            "{ autoGenerateRelation { relations { fromModelId fromColumnId toModelId toColumnId type } } }"
        )["autoGenerateRelation"]
        rels = [r for m in recs for r in m["relations"]]
        if not rels:
            return 0
        saved = self.gql("mutation($d: SaveRelationInput!) { saveRelations(data: $d) }",
                         {"d": {"relations": rels}})["saveRelations"]
        return len(saved)

    def deploy(self) -> dict:
        return self.gql("mutation { deploy(force: true) }", timeout=900)["deploy"]

    # ── knowledge ────────────────────────────────────────────────────────
    def preview(self, sql: str, limit: int = 5) -> dict:
        return self.gql("mutation($d: PreviewSQLDataInput!) { previewSql(data: $d) }",
                        {"d": {"sql": sql, "limit": limit}})["previewSql"]

    def seed_instructions(self, instructions: list[str]) -> int:
        have = {i["instruction"][:60] for i in self.gql("{ instructions { instruction } }")["instructions"]}
        added = 0
        for text in instructions:
            if text[:60] in have:
                continue
            self.gql("mutation($d: CreateInstructionInput!) { createInstruction(data: $d) { id } }",
                     {"d": {"instruction": text, "questions": [], "isDefault": True}})
            added += 1
        return added

    def seed_sql_pairs(self, pairs: list[tuple[str, str]]) -> tuple[int, list[str]]:
        """Validate each pair with previewSql, then store it. Returns (added, failures)."""
        have = {p["question"] for p in self.gql("{ sqlPairs { question } }")["sqlPairs"]}
        added, failures = 0, []
        for question, sql in pairs:
            try:
                self.preview(sql, limit=5)
            except WrenError as exc:
                failures.append(f"{question}: {exc}")
                continue
            if question not in have:
                self.gql("mutation($d: CreateSqlPairInput!) { createSqlPair(data: $d) { id } }",
                         {"d": {"question": question, "sql": sql}})
                added += 1
        return added, failures

    # ── end-to-end question check ────────────────────────────────────────
    def ask(self, question: str, poll_seconds: int = 180) -> dict:
        """Ask through the real AI pipeline; run the first candidate's SQL."""
        t0 = time.time()
        task = self.gql("mutation($d: AskingTaskInput!) { createAskingTask(data: $d) { id } }",
                        {"d": {"question": question}})
        task_id = task["createAskingTask"]["id"]
        result: dict = {}
        while time.time() - t0 < poll_seconds:
            result = self.gql(
                "query($t: String!) { askingTask(taskId: $t) { status type error { code message } candidates { type sql } } }",
                {"t": task_id},
            )["askingTask"] or {}
            if result.get("status") in ("FINISHED", "FAILED", "STOPPED"):
                break
            time.sleep(2)
        out = {"question": question, "status": result.get("status"), "seconds": round(time.time() - t0),
               "error": result.get("error"), "sql": None, "columns": [], "rows": []}
        if result.get("status") == "FINISHED" and result.get("candidates"):
            out["sql"] = result["candidates"][0]["sql"]
            try:
                preview = self.preview(out["sql"], limit=3)
                out["columns"] = [c["name"] for c in preview["columns"]]
                out["rows"] = preview["data"][:3]
            except WrenError as exc:
                out["status"] = "SQL_FAILED"
                out["error"] = {"message": str(exc)}
        return out
