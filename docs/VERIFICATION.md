# 验证记录

日期：2026-11-29 · 环境：macOS Darwin / Python 3.13.12 / PySide6 6.12.0（offscreen）
命令：`QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest app/tests/ -v --basetemp=.testtmp/final`
结果：**14 passed in 1.43s**

---

## 已验证（PASS）

| AC | 测试 | 实测结果 |
|---|---|---|
| AC-P01 | `test_uv_to_polygon` | 球体 OBJ → 2 个闭合 UV 岛，各 24 顶点，面积误差 < 1% |
| AC-P03 | `test_pattern_and_dxf` | DXF 五图层导出成功，缝份偏差 ≈ 0（≤0.5mm） |
| AC-P05 | `test_lineage` | 3 节点链路（model→flatten→pattern）正反查均正确 |
| AC-01 | `test_project_crud` | 新建款号后列表可见，字段完整 |
| AC-02 | `test_project_crud` | 按客户筛选结果正确 |
| AC-10 | `test_mesh_check_valid` | 封闭球体导入成功，指纹入库 |
| AC-11 | `test_mesh_check_invalid` | 开口网格被拒绝，错误信息含"不封闭" |
| AC-12 | `test_model_version` | 每次导入生成新版本，version_no 递增 |
| AC-13 | `test_model_version` | 冻结后只读；改 sha 被数据库触发器拒绝 |
| AC-14 | `test_model_version` | 顶点/面/包围盒信息入库（结构正确，UI 对比待阶段 2） |
| AC-20 | `test_run_immutable` | Run 创建含输入引用/参数/作者/时间，不可变约束生效 |
| AC-21 | `test_run_immutable` | 修改 params_json 被触发器 ABORT |
| AC-42 | `test_param_diff` | n_cones 1→3 的差异字段正确高亮 |
| AC-60 | `test_audit` | 写操作产生 audit_log 记录 |
| AC-61 | `test_backup` | zip 备份可生成并解压，含 projects.db |
| AC-37 | `test_metrics_gate` | 变形 15% 被门禁拒绝，7.64% 通过 |
| GUI 冒烟 | `test_gui_boot_and_tabs` | 主窗口启动，4 个页签正常；纸样生成出 2 片，指标全绿 |

---

## 未验证（环境限制，非缺陷）

| AC | 原因 | 验证方式 |
|---|---|---|
| AC-P02 | BFF 展平路径（Windows CLI/GUI）需 Windows 环境 | 在 Windows 机器上按 `00-feasibility-check.md` 验证 |
| AC-P04 | onedir 打包需 Windows + PyInstaller | 阶段 5 |
| AC-P06 | 可行性终版签字需用户确认 | 待用户签字 |
| AC-33/34 CAD 实测 | DXF 导出已程序验证，但未用真实 CAD 软件打开 | 工厂端开 DXF 复核 |
| AC-35 | 1:1 PDF 打印实测需物理打印机 | 阶段 2 |
| AC-38 | 性能压测（1000 款 / 10 万 Run） | 阶段 2 |
| AC-62/63 | 用户切换 UI、断电恢复实测 | 部分实现，需人工操作验证 |

---

## 验证中发现的失败与修复

共 6 项失败，全部记录于 `DEFECTS.md`：

| 编号 | 现象 | 根因分类 |
|---|---|---|
| DEF-001 | UV 岛 320 个（预期 2） | 测试数据缺陷（每面独占 vt） |
| DEF-002 | shapely.ops.buffer 导入失败 | 依赖 API 版本不兼容（shapely 2.x） |
| DEF-003 | 血缘只返回 1 节点 | 代码缺陷（递归条件用错字段） |
| DEF-004 | 缝份偏差 66mm | 代码缺陷（顶点按序号配对） |
| DEF-005 | 偏差降到 2.07mm 仍失败 | 代码缺陷（取 min 仍受 mitre 角点影响） |
| DEF-006 | 同上 | 修复方案缺陷（顶点距离法不适用）→ 改用边界线距离 |

另有一次环境失败：pytest 临时目录 `/tmp/pytest-of-unknown` 冲突（沙箱 EEXIST），改用工作区 `--basetemp` 解决，非代码缺陷。

---

## 结论

阶段 0（除 Windows 相关 POC）与阶段 1 记录层核心功能**通过验证**。可进入阶段 2 后处理深化。
