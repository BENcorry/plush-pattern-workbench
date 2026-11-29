"""项目 / 模型版本 / 展平 Run / 后处理 Run 的仓储层。

所有写操作带审计；不可变由 schema 触发器强制（AC-21）。
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .audit import log
from .db import now_iso
from .storage import store

ACTIVE_USER = "default"


# ---------- 项目 ----------

def create_project(conn: sqlite3.Connection, code: str, name: str,
                   client: str = "", target_size: str = "", note: str = "",
                   actor: str = ACTIVE_USER) -> int:
    cur = conn.execute(
        "INSERT INTO project(code,name,client,target_size,status,created_at,note) "
        "VALUES(?,?,?,?,'active',?,?)",
        (code, name, client, target_size, now_iso(), note),
    )
    pid = cur.lastrowid
    log(conn, actor, "create_project", "project", pid, {"code": code})
    conn.commit()
    return pid


def list_projects(conn: sqlite3.Connection, status: str | None = None,
                  client: str | None = None) -> list[sqlite3.Row]:
    sql = "SELECT * FROM project WHERE 1=1"
    args: list = []
    if status:
        sql += " AND status=?"
        args.append(status)
    if client:
        sql += " AND client LIKE ?"
        args.append(f"%{client}%")
    sql += " ORDER BY id DESC"
    return conn.execute(sql, args).fetchall()


# ---------- 模型版本 ----------

def add_model_version(conn: sqlite3.Connection, root: Path, project_id: int,
                      obj_path: Path, mesh_info: dict, note: str = "",
                      author: str = ACTIVE_USER) -> int:
    sha, rel = store(root, obj_path, "model")
    row = conn.execute(
        "SELECT MAX(version_no) AS v FROM model_version WHERE project_id=?",
        (project_id,)).fetchone()
    vno = (row["v"] or 0) + 1
    cur = conn.execute(
        "INSERT INTO model_version(project_id,version_no,file_sha256,file_path,"
        "vertex_count,face_count,watertight,nonmanifold_edges,status,author,created_at,note) "
        "VALUES(?,?,?,?,?,?,?,?,'draft',?,?,?)",
        (project_id, vno, sha, str(rel), mesh_info["vertex_count"],
         mesh_info["face_count"], int(mesh_info["watertight"]),
         mesh_info["nonmanifold_edges"], author, now_iso(), note),
    )
    mid = cur.lastrowid
    conn.execute(
        "INSERT INTO artifact(run_type,run_id,kind,sha256,rel_path,size_bytes,created_at) "
        "VALUES('model_version',?,?,?,?,?,?)",
        (mid, "model", sha, str(rel), (Path(root) / rel).stat().st_size, now_iso()),
    )
    log(conn, author, "add_model_version", "model_version", mid,
        {"project_id": project_id, "version_no": vno, "sha256": sha[:12]})
    conn.commit()
    return mid


def set_model_status(conn: sqlite3.Connection, model_id: int, status: str,
                     actor: str = ACTIVE_USER) -> None:
    allowed = {"draft", "qualified", "frozen", "obsolete"}
    if status not in allowed:
        raise ValueError(f"invalid status: {status}")
    conn.execute("UPDATE model_version SET status=? WHERE id=?", (status, model_id))
    log(conn, actor, "set_model_status", "model_version", model_id, {"status": status})
    conn.commit()


def list_model_versions(conn: sqlite3.Connection, project_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM model_version WHERE project_id=? ORDER BY version_no",
        (project_id,)).fetchall()


# ---------- 展平 Run ----------

def create_flatten_run(conn: sqlite3.Connection, root: Path, model_id: int,
                       params: dict, output_obj: Path | None,
                       metrics: dict | None = None, note: str = "",
                       author: str = ACTIVE_USER, parent_id: int | None = None) -> int:
    model = conn.execute("SELECT * FROM model_version WHERE id=?", (model_id,)).fetchone()
    if model is None:
        raise ValueError(f"model_version {model_id} not found")
    out_sha = rel = None
    if output_obj is not None:
        out_sha, rel = store(root, output_obj, "uv")
    cur = conn.execute(
        "INSERT INTO flatten_run(model_version_id,parent_id,params_json,input_sha256,"
        "output_sha256,output_path,metrics_json,status,author,created_at,note) "
        "VALUES(?,?,?,?,?,?,?,'draft',?,?,?)",
        (model_id, parent_id, json.dumps(params, ensure_ascii=False, sort_keys=True),
         model["file_sha256"], out_sha, str(rel) if rel else None,
         json.dumps(metrics or {}, ensure_ascii=False), author, now_iso(), note),
    )
    fid = cur.lastrowid
    log(conn, author, "create_flatten_run", "flatten_run", fid,
        {"model_version_id": model_id, "params": params})
    conn.commit()
    return fid


# ---------- 后处理 Run ----------

def create_pattern_run(conn: sqlite3.Connection, root: Path, flatten_id: int,
                       params: dict, dxf_path: Path | None = None,
                       pdf_path: Path | None = None, metrics: dict | None = None,
                       note: str = "", author: str = ACTIVE_USER,
                       parent_id: int | None = None) -> int:
    flat = conn.execute("SELECT * FROM flatten_run WHERE id=?", (flatten_id,)).fetchone()
    if flat is None:
        raise ValueError(f"flatten_run {flatten_id} not found")
    if flat["status"] == "rejected":
        raise ValueError("cannot derive pattern_run from a rejected flatten_run")
    dxf_sha = dxf_rel = pdf_rel = None
    if dxf_path is not None:
        dxf_sha, dxf_rel = store(root, dxf_path, "pattern")
    if pdf_path is not None:
        _, pdf_rel = store(root, pdf_path, "pdf")
    cur = conn.execute(
        "INSERT INTO pattern_run(flatten_run_id,parent_id,params_json,input_sha256,"
        "output_sha256,dxf_path,pdf_path,metrics_json,status,author,created_at,note) "
        "VALUES(?,?,?,?,?,?,?,?,'draft',?,?,?)",
        (flatten_id, parent_id, json.dumps(params, ensure_ascii=False, sort_keys=True),
         flat["output_sha256"] or flat["input_sha256"], dxf_sha,
         str(dxf_rel) if dxf_rel else None, str(pdf_rel) if pdf_rel else None,
         json.dumps(metrics or {}, ensure_ascii=False), author, now_iso(), note),
    )
    pid = cur.lastrowid
    log(conn, author, "create_pattern_run", "pattern_run", pid,
        {"flatten_run_id": flatten_id, "params": params})
    conn.commit()
    return pid


def set_run_status(conn: sqlite3.Connection, table: str, run_id: int, status: str,
                   actor: str = ACTIVE_USER) -> None:
    if table not in {"flatten_run", "pattern_run"}:
        raise ValueError(f"unsupported table: {table}")
    conn.execute(f"UPDATE {table} SET status=? WHERE id=?", (status, run_id))
    log(conn, actor, "set_run_status", table, run_id, {"status": status})
    conn.commit()
