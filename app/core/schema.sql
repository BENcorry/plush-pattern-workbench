-- 毛绒打版工作台 · 数据库 schema v1
-- 对应 spec 5.1；WAL 模式由 db.py 设置
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS project (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL,
    client      TEXT,
    target_size TEXT,
    status      TEXT NOT NULL DEFAULT 'active',
    created_at  TEXT NOT NULL,
    note        TEXT
);

CREATE TABLE IF NOT EXISTS model_version (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id       INTEGER NOT NULL REFERENCES project(id),
    version_no       INTEGER NOT NULL,
    file_sha256      TEXT NOT NULL,
    file_path        TEXT NOT NULL,
    vertex_count     INTEGER,
    face_count       INTEGER,
    watertight       INTEGER,
    nonmanifold_edges INTEGER,
    status           TEXT NOT NULL DEFAULT 'draft',
    parent_id        INTEGER REFERENCES model_version(id),
    author           TEXT,
    created_at       TEXT NOT NULL,
    note             TEXT,
    UNIQUE(project_id, version_no)
);

CREATE TABLE IF NOT EXISTS flatten_run (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    model_version_id INTEGER NOT NULL REFERENCES model_version(id),
    parent_id      INTEGER REFERENCES flatten_run(id),
    params_json    TEXT NOT NULL,
    input_sha256   TEXT NOT NULL,
    output_sha256  TEXT,
    output_path    TEXT,
    metrics_json   TEXT,
    status         TEXT NOT NULL DEFAULT 'draft',
    author         TEXT,
    created_at     TEXT NOT NULL,
    note           TEXT
);

CREATE TABLE IF NOT EXISTS pattern_run (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    flatten_run_id INTEGER NOT NULL REFERENCES flatten_run(id),
    parent_id      INTEGER REFERENCES pattern_run(id),
    params_json    TEXT NOT NULL,
    input_sha256   TEXT NOT NULL,
    output_sha256  TEXT,
    dxf_path       TEXT,
    pdf_path       TEXT,
    metrics_json   TEXT,
    status         TEXT NOT NULL DEFAULT 'draft',
    author         TEXT,
    created_at     TEXT NOT NULL,
    note           TEXT
);

CREATE TABLE IF NOT EXISTS trial (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    pattern_run_id INTEGER NOT NULL REFERENCES pattern_run(id),
    photo_path     TEXT,
    measured_json  TEXT,
    deviation_pct  REAL,
    issues         TEXT,
    cost_material  REAL,
    cost_labor     REAL,
    created_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS approval (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    pattern_run_id INTEGER NOT NULL REFERENCES pattern_run(id),
    approver       TEXT NOT NULL,
    signed_at      TEXT NOT NULL,
    status         TEXT NOT NULL,
    note           TEXT
);

CREATE TABLE IF NOT EXISTS artifact (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    run_type    TEXT NOT NULL,
    run_id      INTEGER NOT NULL,
    kind        TEXT NOT NULL,
    sha256      TEXT NOT NULL,
    rel_path    TEXT NOT NULL,
    size_bytes  INTEGER,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    actor       TEXT NOT NULL,
    action      TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id   INTEGER,
    detail_json TEXT,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS app_user (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    username    TEXT NOT NULL UNIQUE,
    is_active   INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_model_project ON model_version(project_id);
CREATE INDEX IF NOT EXISTS idx_model_parent  ON model_version(parent_id);
CREATE INDEX IF NOT EXISTS idx_flat_model    ON flatten_run(model_version_id);
CREATE INDEX IF NOT EXISTS idx_flat_parent   ON flatten_run(parent_id);
CREATE INDEX IF NOT EXISTS idx_pat_flat      ON pattern_run(flatten_run_id);
CREATE INDEX IF NOT EXISTS idx_pat_parent    ON pattern_run(parent_id);
CREATE INDEX IF NOT EXISTS idx_trial_pat     ON trial(pattern_run_id);
CREATE INDEX IF NOT EXISTS idx_appr_pat      ON approval(pattern_run_id);
CREATE INDEX IF NOT EXISTS idx_artifact_run  ON artifact(run_type, run_id);
CREATE INDEX IF NOT EXISTS idx_artifact_sha  ON artifact(sha256);
CREATE INDEX IF NOT EXISTS idx_audit_time    ON audit_log(created_at);
CREATE INDEX IF NOT EXISTS idx_audit_target  ON audit_log(target_type, target_id);

-- 不可变约束（NFR-06 / AC-21）：参数与输入输出一旦写入禁止修改；
-- 状态只能单向流转，frozen/delivered 为终态。
CREATE TRIGGER IF NOT EXISTS trg_flat_immutable BEFORE UPDATE ON flatten_run
WHEN OLD.params_json != NEW.params_json
  OR OLD.input_sha256 != NEW.input_sha256
  OR OLD.output_sha256 IS NOT NEW.output_sha256
  OR OLD.output_path IS NOT NEW.output_path
  OR (OLD.status IN ('frozen','rejected') AND OLD.status != NEW.status)
BEGIN
  SELECT RAISE(ABORT, 'flatten_run is immutable; derive a new run instead');
END;

CREATE TRIGGER IF NOT EXISTS trg_pat_immutable BEFORE UPDATE ON pattern_run
WHEN OLD.params_json != NEW.params_json
  OR OLD.input_sha256 != NEW.input_sha256
  OR OLD.output_sha256 IS NOT NEW.output_sha256
  OR OLD.dxf_path IS NOT NEW.dxf_path
  OR (OLD.status IN ('frozen','delivered') AND OLD.status != NEW.status)
BEGIN
  SELECT RAISE(ABORT, 'pattern_run is immutable; derive a new run instead');
END;

CREATE TRIGGER IF NOT EXISTS trg_model_immutable BEFORE UPDATE ON model_version
WHEN OLD.file_sha256 != NEW.file_sha256
  OR OLD.file_path != NEW.file_path
  OR OLD.vertex_count IS NOT NEW.vertex_count
  OR OLD.face_count IS NOT NEW.face_count
  OR (OLD.status = 'frozen' AND OLD.status != NEW.status)
BEGIN
  SELECT RAISE(ABORT, 'model_version is immutable; derive a new version instead');
END;
