# PetGarden · 班级宠物园

给小学教师用的离线课堂宠物养成工具：老师给学生的课堂表现加减分：宠物成长值只涨不跌（每日上限 5，阶段阈值 0/15/35/60/90），本周表现周一重置；减分只进教师记录，大屏不显示分数、排名与难过表情；全班宠物一屏排满投到教室大屏。

**U 盘绿色便携版（P0）**：老师把整个文件夹拷到 U 盘，插到教室 Windows 触屏大屏双击 `PetGarden.exe`，全屏打开、触屏操作；下课点「退出」拔盘带走。**免安装、免联网、免账号、免服务器**，数据只保存在 U 盘的 `data/` 里，换教室换电脑继续用。

技术栈：Python 3.12 + FastAPI + SQLite + Alembic；Vue 3 + TypeScript + Vite；PyInstaller onedir 打包 + pywebview（WebView2）全屏窗口，缺失时降级 Edge 应用模式；宠物为内联 SVG + CSS 动画，无图片资源、完全离线。

## 老师使用（便携版）

1. 把整个 `PetGarden` 文件夹拷到 U 盘（不要只拷 exe）。
2. 插到教室大屏电脑，双击 `PetGarden.exe`。
3. 首次若弹「Windows 已保护你的电脑」：点「更多信息」→「仍要运行」。
4. 下课点界面右上角「退出」，确认关闭后再拔 U 盘。

详细说明见发布目录里的 `使用说明.txt`。要点：

- 数据在 U 盘 `data/`，不要删、不要改名；程序自动备份，设置页可查看/恢复/导出到 U 盘。
- 建议每周把 `data/` 拷一份到办公室电脑防 U 盘丢失。
- 升级：覆盖新版 `PetGarden.exe` 与 `_internal/`，不要动 `data/`；旧数据自动无损迁移。
- 若学校电脑禁止运行 U 盘程序（AppLocker/组策略），任何绿色软件都打不开，需信息老师加白名单。

## 拿到便携版

### 方式一：GitHub Actions（推荐，无需本地环境）

仓库 Actions 页 → `Build Windows portable` → 下载 artifact `PetGarden-portable`，解压得到 `PetGarden/` 文件夹（含 `PetGarden.exe`、`data/`、`使用说明.txt`、隐藏的 `_internal/`），整夹拷到 U 盘即可。zip 附 SHA256 校验值。

### 方式二：Windows 本地构建

前置：Python 3.12+、uv、Node.js 20+。

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
```

产物：`dist-release\PetGarden\` 与 `dist-release\PetGarden-portable.zip`。

> PyInstaller 不支持交叉编译，Windows exe 只能在 Windows 上构建（本地或 Actions 的 Windows runner）。

## 开发模式

```bash
uv sync --group dev
cd frontend && npm ci && npm run build && cd ..
uv run petgarden serve            # http://127.0.0.1:8000，仅回环
```

- 开发数据默认在仓库 `data/`，可用 `PETGARDEN_DATA_DIR` 覆盖（冻结版忽略该变量，数据只落 exe 旁 `data/`）。
- 不再支持局域网 `0.0.0.0` 模式：无登录系统暴露到局域网等于同网段任意改数据，便携版定位下直接删除。
- 前端开发：`cd frontend && npm run dev`（Vite 代理到后端）。

## 数据与可靠性

- SQLite `journal_mode=DELETE` + `synchronous=FULL`（U 盘场景比 WAL 更抗直接拔盘）。
- Alembic 迁移：旧库（无 `alembic_version`）自动 stamp 基线接管，迁移前自动备份，失败自动回滚。
- 自动备份：每日/每周/退出/迁移前/导入前/恢复前快照，轮换保留（近期 7、每周 4、操作前 5）。
- 启动完整性检查：主库损坏自动从最近有效备份恢复，损坏文件保留为 `petgarden.corrupt-*.db` 待查，并给老师可见提示；无有效备份时明确报错，绝不悄悄建空库。
- 导出落 `data/exports/`；日志落 `data/logs/`（按天、封顶、保留 7 天，不记学生姓名与积分明细）。
- 前端偏好（上次班级、排序）存数据库设置，不依赖浏览器 localStorage。
- 服务只绑 `127.0.0.1` 随机端口，写接口需启动令牌；单实例互斥，重复双击唤起已有窗口。

## 测试

```bash
uv run pytest -q                  # 后端（含旧库接管/损坏恢复/轮换/令牌/路径锚点）
cd frontend
npm run typecheck
npx vitest run                    # 含原因气泡/出勤开关/一屏布局算法
npm run build
```

## 实现状态（P0 + P1 + P2 + P3）

- **已实现**：便携启动器（单实例、启动画面、路径锚点、可写自检、随机端口+令牌、pywebview 全屏、Edge 降级、安全退出、教师语言报错）；数据可靠性（DELETE+FULL、Alembic 接管、备份轮换、完整性恢复、导出落盘、偏好入库、日志封顶）；打包（PyInstaller onedir spec、图标/版本资源、Windows 构建脚本、使用说明、Actions Windows 构建）；触屏最小集（45 人 1080p 一屏排满、原因气泡替代右键、出勤开关、按钮热区上调、退出常驻、`display_sort` 生效）。
- **已测试**：后端与前端自动化测试（见上命令）；旧 schema fixture 库升级后班级/学生/积分/事件计数不变。
- **已实现（P1）**：双轨数值（成长只涨、每日上限、本周表现周一重置、减分不进大屏、删按分排序与大屏数值）；宠物实例化（起名、性格标签、毕业进荣誉区、伙伴相册、全量历史分页筛选）；动画地基（部件级 SVG 状态机：待机/好奇/开心/睡觉，难过仅教师私有视图；jump/interact/levelup/evolve 动作层带优先级；六物种签名动作；粒子/光环特效对象池；质量分级与 prefers-reduced-motion）。
- **已实现（P2）**：小组栖息地（建组/自动蛇形分组/点选分配、栖息地五阶段随小组共同成长、小组/全班表扬与整批撤销）；周事件 8 个合作模板零配置按周自动轮换（distinct-student 防刷、每人每日贡献封顶、每周可换 2 次或关闭、完成长出永久花园元素并触发全班庆祝）；周五仪式五步流程（花园回顾→达标小组→本周之星多样荣誉→毕业典礼→下周预告，学期覆盖率追踪、近三周同类获奖降权、荣誉落库防重复）；公平提醒仅教师可见（本周未被表扬/长期未点名/私下关怀，可关闭）；点名顺手表扬；座位图编辑与大屏按座位显示；动画第二阶段（走路步态与栖息地走动、迎新走入、毕业走向荣誉区、小组/全班庆祝编排、花园生长动画，沿用状态机/质量分级/reduced-motion）。
- **已实现（P3）**：教师周报（覆盖率/类别分布/集中度提醒/未被表扬名单/小组达标周数）；家长会一页纸（无排名无减分、选学生一键生成、可打印）；CSV 导出到 `data/exports/`（UTF-8 BOM，Excel 直接开）；学期归档（旧班只读、数据完整可查）与新学期快速开张（可沿用名单/分组/座位）；第二备份提醒（超一周未导出时提醒，可延后）；设置页查看最近日志、一键导出诊断包（不含学生姓名与分数明细）。
- **数据迁移**：Alembic `0003_ecology_archive` 新增 groups/weekly_events/garden_elements/honors 与归档/分组/座位字段，P1 结构库升级零丢失（迁移前自动备份）；备份导出 v3，导入兼容 v1/v2/v3。
- **待 Windows 实机验收**：exe 实际构建与双击启动、SmartScreen/杀软拦截、WebView2 缺失降级、真实触屏手感、U 盘直接拔出恢复、学校策略限制、45 只宠物同屏帧率。
