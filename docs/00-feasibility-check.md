# 可行性校验报告

日期：2026-11-29
对象：Windows 桌面版「3D → 毛绒开板」打版管理系统
结论：**GO（有条件）** — 技术链路全部可通，但存在 1 个高风险 POC 必须先验证，否则阶段 2 有返工风险。

---

## 1. 逐项校验

| 环节 | 选型 | 校验结果 | 依据 | 风险 |
|---|---|---|---|---|
| GUI 框架 | PySide6 | ✅ 可行 | 官方 Qt for Python，LGPLv3，允许闭源商用；pip 直接装；Windows amd64 支持 | 低 |
| Python | 3.11 | ✅ 可行 | PySide6 6.6+ / ezdxf 1.x / trimesh 均支持 | 低 |
| 元数据存储 | SQLite | ✅ 可行 | Python 内置 sqlite3，零安装；单文件便于备份 | 低 |
| 3D 模型检查 | trimesh | ✅ 可行 | MIT；`is_watertight`、`is_manifold`、面积/边长计算齐全 | 低 |
| 曲面展平 | BFF CLI | ⚠️ 条件可行 | MIT；CLI 语法 `bff-command-line in.obj out.obj`，UV 写入 `vt` 字段；支持 `--nCones=N` 自动锥点 | 中：Windows CLI 需自编译 |
| 几何后处理 | shapely | ✅ 可行 | BSD；Polygon/buffer/轮廓运算成熟 | 低 |
| DXF 导出 | ezdxf | ✅ 可行 | MIT；支持 R2018、图层、真实毫米坐标 | 低 |
| 打包分发 | PyInstaller + NSIS | ⚠️ 条件可行 | PySide6 官方支持打包；但必须用 **onedir**，onefile 对 Qt6 插件不可靠 | 中 |
| 许可证 | 全链路 | ✅ 合规 | PySide6=LGPLv3（闭源可用，保留声明）；BFF/ezdxf/trimesh=MIT；shapely=BSD；SQLite=公有领域 | 低 |

---

## 2. 三个必须先解决的风险点

### R1（高）UV → 2D 裁片轮廓的还原
BFF 输出的 OBJ 里，`vt` 是每个三角面角的 UV 坐标，不是按裁片组织的多边形。需要从三角网格重建「每个 UV 岛的外轮廓」。

- ** why it matters**：这一步错了，后面全部白做。
- **可行性**：算法上可解（按 UV 坐标聚类岛 → 提取边界环 → 转成 shapely Polygon）。但需验证：跨缝复制顶点、岛之间 UV 重叠、非流形切缝处的边界闭合。
- **动作**：POC-1，阶段 0 必须完成，不通过则整个方案重评。

### R2（中）BFF Windows CLI 编译
官方 Release `windows-v1.5.zip` 是 **GUI 版**；CLI 版在 Windows 需 Visual Studio + SuiteSparse + OpenBLAS 手工编译，官方明确说"相当费劲"。

- **缓解路径（按优先级）**：
  1. 用现成 GUI 版人工展平，导出带 UV 的 OBJ → 程序只做后处理（阶段 1–2 完全不依赖 CLI）
  2. 编译 CLI，一次性投入，打包进 exe（阶段 3）
  3. 兜底：`confmap`（纯 Python，MIT，NumPy+SciPy 实现 BFF/CETM），无锥点/边界编辑，变形控制弱但能跑通
- **结论**：不阻塞启动，只影响阶段 3 的自动化程度。

### R3（中）PyInstaller + Qt6 插件
两个已知坑：
- 构建机若装了系统级 PySide6，PyInstaller 会静默选错 → 必须在隔离 venv 里构建
- `--onefile` 对 Qt6 插件打包不可靠 → 用 `--onedir`，再跑 `windeployqt` 补齐插件
- 未签名 exe 会触发 Windows SmartScreen → 小工厂内部使用可接受，外发需代码签名

---

## 3. 阶段 0 POC 清单（必须先跑）

| POC | 验证内容 | 通过标准 | 对应风险 |
|---|---|---|---|
| POC-1 | OBJ → BFF → UV 岛轮廓还原 | 一个带 2 个缝线的球体，导出的 UV 能正确分成 2 个闭合多边形，面积误差 < 1% | R1 |
| POC-2 | BFF Windows 可执行 | GUI 版能导出带 `vt` 的 OBJ；CLI 编译成功或确认 confmap 兜底 | R2 |
| POC-3 | shapely 偏移 + ezdxf 分层导出 | 生成 4 图层 DXF，CUTLINE 与 SEWLINE 间距 = 设定缝份，误差 ≤ 0.1mm | — |
| POC-4 | PySide6 最小窗口打包 | onedir 产物在干净 Windows 启动，无缺失 DLL | R3 |
| POC-5 | SQLite 血缘查询 | 给定后处理 ID，能反查到模型版本和展平参数 | — |

**Gate**：POC-1 不通过 → 暂停项目，重新评估展平工具（换 Blender 内置 UV + 自写展开，或引入 Seams to Fur Patterns 的 BFF 后端思路）。

---

## 4. 明确不可行 / 不投入

| 项 | 原因 |
|---|---|
| 全自动生成可量产纸样 | 缝线布局靠人工经验，无开源方案 |
| 填充棉回弹精确仿真 | 物理未达标，Plush Pattern Lab 实测仍有穿插 |
| 替代产前样签字 | 物理验证不可省，法律责任 |

---

## 5. 最终判定

**GO**。阶段 1（记录层）和阶段 2（后处理）完全不依赖有风险的 BFF CLI 编译，可立即开工。阶段 0 的 POC-1 是唯一硬门槛，须在两周内完成。
