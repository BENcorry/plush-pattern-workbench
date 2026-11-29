"""血缘正反查（FR-40/41/42，AC-40/42）。

血缘是跨表的三段链：
  model_version --(flatten_run.model_version_id)--> flatten_run
  flatten_run   --(pattern_run.flatten_run_id)----> pattern_run
同表内的 parent_id 表示"派生版本"，不是跨阶段血缘。
"""
from __future__ import annotations

import json
import sqlite3

TABLES = ("model_version", "flatten_run", "pattern_run")


def upstream(conn: sqlite3.Connection, table: str, run_id: int) -> list[dict]:
    """反向列完整上游链（含自身，depth=0 为自身）。"""
    if table not in TABLES:
        raise ValueError(f"unsupported table: {table}")
    chain = [{"kind": table, "id": run_id}]
    if table == "pattern_run":
        row = conn.execute(
            "SELECT flatten_run_id FROM pattern_run WHERE id=?", (run_id,)).fetchone()
        if row and row["flatten_run_id"]:
            chain.append({"kind": "flatten_run", "id": row["flatten_run_id"]})
            fr = conn.execute(
                "SELECT model_version_id FROM flatten_run WHERE id=?",
                (row["flatten_run_id"],)).fetchone()
            if fr and fr["model_version_id"]:
                chain.append({"kind": "model_version", "id": fr["model_version_id"]})
    elif table == "flatten_run":
        row = conn.execute(
            "SELECT model_version_id FROM flatten_run WHERE id=?", (run_id,)).fetchone()
        if row and row["model_version_id"]:
            chain.append({"kind": "model_version", "id": row["model_version_id"]})
    for i, node in enumerate(chain):
        node["depth"] = i
    return chain


def downstream(conn: sqlite3.Connection, table: str, run_id: int) -> list[dict]:
    """正向列所有下游（含自身，depth 0 为自身）。"""
    if table not in TABLES:
        raise ValueError(f"unsupported table: {table}")
    chain = [{"kind": table, "id": run_id, "depth": 0}]
    if table == "model_version":
        for r in conn.execute(
                "SELECT id FROM flatten_run WHERE model_version_id=? ORDER BY id", (run_id,)):
            chain.append({"kind": "flatten_run", "id": r["id"], "depth": 1})
            for p in conn.execute(
                    "SELECT id FROM pattern_run WHERE flatten_run_id=? ORDER BY id", (r["id"],)):
                chain.append({"kind": "pattern_run", "id": p["id"], "depth": 2})
    elif table == "flatten_run":
        for p in conn.execute(
                "SELECT id FROM pattern_run WHERE flatten_run_id=? ORDER BY id", (run_id,)):
            chain.append({"kind": "pattern_run", "id": p["id"], "depth": 1})
    return chain


def _detail(conn: sqlite3.Connection, table: str, run_id: int) -> dict | None:
    row = conn.execute(f"SELECT * FROM {table} WHERE id=?", (run_id,)).fetchone()
    if row is None:
        return None
    d = dict(row)
    for key in ("params_json", "metrics_json"):
        if key in d and d[key]:
            d[key] = json.loads(d[key])
    return d


def full_chain(conn: sqlite3.Connection, table: str, run_id: int) -> dict:
    """一次性给出上游详情、下游列表、当前节点详情。"""
    up = upstream(conn, table, run_id)
    down = downstream(conn, table, run_id)
    return {
        "current": _detail(conn, table, run_id),
        "upstream": [
            {"table": n["kind"], "id": n["id"], "detail": _detail(conn, n["kind"], n["id"])}
            for n in up if n["id"] != run_id or n["kind"] != table
        ],
        "downstream": [
            {"table": n["kind"], "id": n["id"], "depth": n["depth"],
             "detail": _detail(conn, n["kind"], n["id"])}
            for n in down if n["id"] != run_id or n["kind"] != table
        ],
    }


def diff_params(conn: sqlite3.Connection, table: str, id_a: int, id_b: int) -> dict:
    """两版参数 diff，返回差异字段高亮所需结构。"""
    if table not in TABLES:
        raise ValueError(f"unsupported table: {table}")
    a = _detail(conn, table, id_a)
    b = _detail(conn, table, id_b)
    if a is None or b is None:
        raise ValueError("run not found")
    pa = a.get("params_json") or {}
    pb = b.get("params_json") or {}
    ma = a.get("metrics_json") or {}
    mb = b.get("metrics_json") or {}
    result = {"table": table, "a": id_a, "b": id_b, "fields": []}
    for group, left, right in (("param", pa, pb), ("metric", ma, mb)):
        for key in sorted(set(left) | set(right)):
            va, vb = left.get(key), right.get(key)
            if va != vb:
                result["fields"].append(
                    {"group": group, "key": key, "a": va, "b": vb})
    return result
