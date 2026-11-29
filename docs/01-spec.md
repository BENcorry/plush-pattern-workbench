# SDD Spec — 3D 毛绒开板打版管理系统

版本：v0.1
日期：2026-11-29
状态：待评审

---

## 1. 产品定义

### 1.1 一句话
Windows 本地桌面程序，把「3D 模型 → 展平 → 纸样」的每次操作记成一条不可变记录，串成血缘链，让任何一张 DXF 都能反查到它的模型和参数，并对纸样质量做自动快检。

### 1.2 目标用户
小型毛绒玩具厂的打版师 / 版房主管。单人单机为主，可多人共用一台机器。

### 1.3 核心目标
| 编号 | 目标 | 衡量 |
|---|---|---|
| G1 | 可追溯 | 任一 DXF 3 次点击内看到完整上游链 |
| G2 | 可复现 | 相同输入+参数重跑，输出 hash 一致 |
| G3 | 质量客观化 | 面积变形/边长误差/刀口配对自动计算，超标禁止定版 |
| G4 | 不丢经验 | 参数、试缝反馈沉淀在系统，不随人员流动丢失 |

### 1.4 非目标（明确不做）
- 3D 建模本身（继续用 Blender）
- 画缝线（人工在 Blender 完成）
- 自动出可量产纸样（技术不可行）
- Web / 云同步 / 多端（用户明确不要）

---

## 2. 术语

| 术语 | 定义 |
|---|---|
| **Run** | 一次不可变操作记录，含输入引用、参数快照、指标、输出 hash |
| **产物** | Run 生成的文件（OBJ / UV JSON / DXF / PDF / 图片） |
| **血缘链** | 模型版本 → 展平 Run → 后处理 Run 的有向关系 |
| **指纹** | 文件 SHA256，用于去重和防篡改 |
| **定版** | 状态标记，锁定后只读，修改必须派生新版本 |
| **UV 岛** | BFF 展平后一个连通的 UV 区域，对应一片裁片 |
| **净缝线** |缝合线，成衣尺寸线 |
| **裁切线** | 净缝线 + 缝份，实际裁剪线 |

---

## 3. 功能需求

### 3.1 项目与款号（P1）
- FR-01 新建/编辑款号：编号、名称、客户、目标尺寸、创建时间
- FR-02 项目列表：按状态/客户筛选
- FR-03 项目详情页：展示该款号的血缘图

### 3.2 模型库（P0）
- FR-10 导入 OBJ/STL → 自动校验封闭流形、非流形边、零面积面（trimesh）
- FR-11 保存模型版本：版本名、指纹、变更说明、作者、时间
- FR-12 版本状态：草稿 / 合格 / 冻结 / 废弃；冻结后只读
- FR-13 版本对比：两版顶点数、面数、包围盒差异

### 3.3 展平库（P0）
- FR-20 选择模型版本 → 配置 BFF 参数（锥点数、归一化、缩放）→ 执行展平
- FR-21 记录展平 Run：输入模型 ID + 参数快照 + 输出 UV 文件指纹
- FR-22 自动计算并入库：面积变形率、边长误差、UV 岛数量、翻面数
- FR-23 展平结果 2D 预览（UV 岛轮廓）
- FR-24 不通过质量门槛的展平 Run 标记为「不合格」，禁止进入下一阶段

### 3.4 后处理库（P0）
- FR-30 选择合格展平 Run → 配置缝份、毛向、刀口规则
- FR-31 UV 岛 → 闭合多边形 → 净缝线 / 裁切线双层
- FR-32 相邻片共享边自动配对，生成 notch
- FR-33 生成分层 DXF（SEWLINE / CUTLINE / GRAINLINE / NOTCHES / LABELS），1:1 毫米
- FR-34 导出 1:1 PDF（含 100mm 校准框）
- FR-35 记录后处理 Run：参数快照 + 指标 + DXF 指纹

### 3.5 血缘与查询（P0）
- FR-40 给定任一 ID，正向列下游、反向列上游
- FR-41 血缘图可视化（节点 = Run，连线 = 依赖）
- FR-42 参数 diff：任选两版展平/后处理，列出参数与指标差异

### 3.6 试缝与定版（P1）
- FR-50 试缝记录：上传照片、量测尺寸偏差、问题备注、料/工成本
- FR-51 试缝记录挂到具体后处理 Run
- FR-52 审批：审批人签字后，后处理 Run 状态转「定版」
- FR-53 交付包：打包 DXF + PDF + 工艺单 + 色卡清单，生成清单文件

### 3.7 系统（P1）
- FR-60 操作审计日志：谁、何时、对哪个 ID 做了什么
- FR-61 本地备份：一键打包整个数据目录为 zip
- FR-62 用户切换：简单用户名，无密码（小工厂场景）

---

## 4. 非功能需求

| 编号 | 需求 |
|---|---|
| NFR-01 | Windows 10/11 x64，离线运行，无需管理员权限 |
| NFR-02 | 数据目录单文件夹，可整体复制到另一台机器 |
| NFR-03 | 1000 款 / 10 万 Run 规模下，列表与血缘查询 < 2 秒 |
| NFR-04 | 任何 Run 一旦创建不可编辑，只能派生新版本 |
| NFR-05 |  licensed 组件声明随安装包附带（PySide6 LGPLv3、MIT、BSD） |
| NFR-06 | 程序崩溃或断电后，SQLite 不损坏（WAL 模式 + 事务） |
| NFR-07 | 单文件产物 ≤ 50MB；大网格自动简化提示 |

---

## 5. 数据模型

### 5.1 核心表

```
project(款号)
  id, code, name, client, target_size, status, created_at, note

model_version(模型历史)
  id, project_id, version_no, file_sha256, file_path,
  vertex_count, face_count, watertight(bool), nonmanifold_edges(int),
  status[draft|qualified|frozen|obsolete], parent_id,
  author, created_at, note

flatten_run(展平历史)
  id, model_version_id, parent_id,
  params_json{n_cones, normalize_uvs, scaling, backend},
  input_sha256, output_sha256, output_path,
  metrics_json{area_dist_p95, edge_error_p95, island_count, flipped},
  status[draft|qualified|rejected|frozen], author, created_at, note

pattern_run(后处理历史)
  id, flatten_run_id, parent_id,
  params_json{seam_allowance, grain_angle, notch_rule, layer_map},
  input_sha256, output_sha256, dxf_path, pdf_path,
  metrics_json{seam_allowance_dev, notch_pair_rate, min_angle, print_scale},
  status[draft|qualified|frozen|delivered], author, created_at, note

trial(试缝记录)
  id, pattern_run_id, photo_path, measured_json, deviation_pct,
  issues, cost_material, cost_labor, created_at

approval(审批)
  id, pattern_run_id, approver, signed_at, status, note

artifact(产物索引)
  id, run_type, run_id, kind, sha256, rel_path, size_bytes, created_at

audit_log(审计)
  id, actor, action, target_type, target_id, detail_json, created_at
```

### 5.2 血缘关系
`project → model_version → flatten_run → pattern_run → trial / approval`
每条边由子记录的父 ID 字段表达；查询时递归 CTE 展开。

### 5.3 目录约定
```
<项目根>/
  projects.db
  artifacts/
    model/<sha前2>/<sha>.obj
    uv/<sha前2>/<sha>.obj
    pattern/<sha前2>/<sha>.dxf
    pdf/<sha前2>/<sha>.pdf
    trial/<pattern_run_id>/<filename>
  backups/
  licenses/
```

---

## 6. 接口

| 接口 | 输入 | 输出 | 实现 |
|---|---|---|---|
| I-MESH-CHECK | OBJ 路径 | 顶点数/面数/流形/非流形边 | trimesh |
| I-FLATTEN | OBJ + 参数 | 带 UV 的 OBJ | BFF CLI 子进程；兜底 confmap |
| I-UV-TO-POLY | 带 UV 的 OBJ | UV 岛多边形列表 | 自研（texcoord 聚类 → 边界环 → shapely Polygon） |
| I-PATTERN | 多边形 + 参数 | 分层 DXF + 1:1 PDF | shapely + ezdxf + QPrinter |
| I-METRICS | 3D 网格 + 2D 多边形 | 变形/误差指标 | numpy + shapely |
| I-LINEAGE | Run ID | 上下游 ID 列表 | SQLite 递归 CTE |

---

## 7. 约束与假设

- **A1**：缝线由打版师在 Blender 里画好再导入，系统不做自动缝线。
- **A2**：模型必须是封闭流形；不合规拒绝入库。
- **A3**：BFF CLI 在 Windows 上可能需自编译；阶段 1–2 用 GUI 手工导出 OBJ 替代。
- **A4**：面积变形阈值默认 10%，边长误差 3%，可在项目设置调整。
- **A5**：本系统不替代产前样签字，审批记录仅作内部留痕。

---

## 8. 验收映射
每条功能需求对应 `04-acceptance.md` 中的一条验收项，编号一致（FR-xx ↔ AC-xx）。
