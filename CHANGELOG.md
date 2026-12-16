# 更新日志（Changelog）

本文件记录「DeepSeek EA 三版本」公开发行二进制包的变更。

---

## 文档更新 — 2026-12-16

- 新增 **`DATABASE_CONNECT.md`**：说明 SQLite 本地数据库没有服务器地址/端口/连接串；完整给出 DB Browser for SQLite、`sqlite3` 命令行、Python `sqlite3`、DBeaver/VS Code 等打开方式，以及如何用 `PRAGMA integrity_check`、表清单和行数查询验证连接/读取成功，并附常见报错排查。二进制与 v1.2.0 相同。

---

## v1.2.0 — 2026-12-16

### 修复不下单：入场参考价/止损缓冲、拒单日志与阈值调整

- **01 版桥参考价修正**：01 版开仓参考价由中间价改为执行侧（BUY 用 ask、SELL 用 bid），避免与 EA 的实价滑点/风险校验口径不一致导致 `entry_drift_limit` 或风险校验拒单。
- **SL/TP 预留入场滑点缓冲（三版桥）**：`atr_stop_prices` 的最小止损余量从 0.2 USD 提高到 1.2 USD（在 `MinSlUSD` 基础上），这样在允许的入场滑点（预设 1.0 USD）内，实价相对 SL/TP 的距离仍保持在 `MinSlUSD~MaxSlUSD` 之间，不再因价格正常波动触发 `risk_reward_or_stop_level` 拒单。
- **02 / 03 版拒单日志**：不再静默拦截，每个 `decision_id` 只打印一次拒绝原因（`spread_limit`、`entry_drift_limit`、`news_filter_calendar_unavailable`、`news_filter_block`、`trade_session_block`、`review_lock`、`position_or_order_open`、`loss_cooldown`、`daily_loss_limit`、`risk_reward_or_stop_level` 等）；01 版日志补充实际点差/滑点/风险数值。
- **默认点差上限放宽**：三版 EA 默认 `MaxSpreadUSD` 由 0.50 调到 0.80；本机 50USD 预设同步更新为 `MaxSpreadPoints=80`、`MaxSpreadUSD=0.80`、`MaxEntryDriftUSD=1.0`。
- **原子写入临时文件唯一化**：三版 EA 的临时文件名加上 tick 后缀，减少同一目录下多实例写入时的 `.tmp` 冲突，并保留 `FileMove` 失败时的直接写入回退。
- 三版 EA 重新编译（0 errors / 0 warnings）；三版 Win/Mac 桥重新打包；单测 01 25/25、02 28/28、03 25/25。

---

## v1.1.0 — 2026-12-16

### 彻底去掉共享文件：每个 MT5 终端独立本地 `MQL5\Files`

- **不再使用共享 `Common\Files`**：三版 EA 改为读写各自 MT5 终端实例自己的本地 `MQL5\Files\ai_v2_<版本>\`（`snapshot.json`、`decision.json`、`closed_trade.json`、`review_ack.json`、`bridge_status.json` 等全部按终端独立），多个 MT5 终端/账户同时运行同一版本不会再抢同一个 `snapshot.json.tmp`，解决 `Atomic replace failed snapshot.json err=5004/5019`。
- **桥自动发现多终端**：桥程序启动后自动扫描本机所有 MT5 终端实例的本地 `MQL5\Files` 目录（Windows `%APPDATA%\MetaQuotes\Terminal\<实例>\MQL5\Files`；Mac Wine 便携目录与标准 `Terminal\<实例>\MQL5\Files`），对每个终端独立处理各自的 `ai_v2_*` 文件；也可用环境变量 `MT5_TERMINAL_FILES` 或 `--io-dir`/`--ai-dir` 指定自定义目录。
- **原子写入容错**：EA 在 `FileMove(..., FILE_REWRITE)` 偶发失败时回退直接写入目标文件，避免快照/状态丢失。
- 三版 EA 重新编译（0 errors / 0 warnings）；三版 Win/Mac 桥重新打包；单测 01 25/25、02 28/28、03 25/25。
- 文档同步更新所有通信文件路径、安装说明与多终端说明；数据库位置不变（每版 `data/memory.db`）。

---

## v1.0.8 — 2026-12-16

### 文档重做：补全安装指南与数据库说明（二进制同 v1.0.7）

- 重写根目录 `README.md`，新增文档导航与发布包目录结构（标出 `data/memory.db` 位置）。
- 新增 `INSTALL_WINDOWS.md`、`INSTALL_MAC.md` 完整分步安装指南（EA 安装、API Key 配置、桥启动、中文参数面板、模拟盘清单、常见问题、数据库位置）。
- 新增 `DATABASE.md`：详细说明三版数据库在 Windows/macOS 的位置、表结构（`trades` / `lessons` / `rules_summary`，03 另含 `manage_actions`）、写入规则（仅止损平仓）、查看方式（DB Browser / sqlite3）、备份清空与隐私提醒。
- 重写三个版本各自的 `README.md`：按当前 v1.0.5+ 的 EMA+ATR 本地开仓、仅止损复盘入库规则更新说明，并列出每版完整文件清单与数据库位置。
- 更新 `VERSIONS.md` 与 `RISK_AND_SECURITY.md`：同步当前开仓/复盘逻辑与数据库隐私说明。
- 本版本 **不修改 EA/桥二进制**，仅文档与打包内容说明更新。

---

## v1.0.7 — 2026-12-16

### 发布包内置空数据库

- 三版每个平台文件夹（`windows/`、`mac/`）下新增 `data/memory.db`：这是对应版本已初始化好的 SQLite 空库（`trades` / `lessons` / `rules_summary`，03 版另含 `manage_actions`），**0 条交易记录**，不含任何个人数据或 API Key。
- 桥启动后直接使用该库；只有**止损（SL）**平仓的复盘记录会写入数据库，止盈及其它平仓不写库。若删除 `data/memory.db`，桥启动时会自动重新创建空库。
- 可直接用 DB Browser for SQLite 或 `sqlite3` 打开每个版本自己的 `data/memory.db` 查看复盘记录和教训。

---

## v1.0.6 — 2026-12-16

### 修复实盘环境门禁误报 `trade_session_block`

- **原因**：01 / 03 版 EA 的品种交易时段检查调用 `SymbolInfoSessionTrade`；在部分经纪商（如 DPrimeVU `XAUUSD.c`）拿不到有效时段表时被误判为休市，导致每个开仓信号都被 `trade_session_block` 拦截。
- **修复**：经纪商未返回任何交易时段数据时不再直接判休市；仅在品种交易模式为 `SYMBOL_TRADE_MODE_FULL`（可完整交易）且当前报价有效、新鲜（tick 时间与服务器时间差 ≤ 29 秒）时回退放行。经纪商明确返回了时段表时仍按 session 表检查，session 明确拒绝仍然生效。
- **日志去重**：01 版同一 `decision_id` 被环境门禁拒绝时只打印一次日志，不再每 tick 刷屏；被拒绝的信号不标记为已消费，环境恢复后在其有效期内仍可重新通过。
- 01、03 版 `.ex5` 已重新编译（0 errors / 0 warnings）；02 版不涉及该检查，未改动。
- 三版单测全部通过：01 25/25、02 28/28、03 25/25。

---

## v1.0.5 — 2026-12-15

### 开仓只保留 EMA + ATR，本地直接下单

- **去掉多余指标**：删除 MACD、RSI、ADX 以及重复字段，开仓只保留 EMA（判断方向）和 ATR（计算止损止盈距离）/当前价格/点差。
- **方向只看 EMA**：H1/M15 的 EMA20/EMA50 与斜率一致时产生方向（BUY/SELL），不一致本地 HOLD。
- **不再等模型拍板开仓**：方向一致时桥直接按 M5 ATR 计算 SL/TP 并写 `decision.json`，写入速度达到秒级，避免模型思考期间的 `entry_drift_limit` 拦截和长时间 HOLD；SL/TP 自动保证止损 2.5~8.0 美元、盈亏比 ≥1.5、保留 2 位小数。
- DeepSeek 仍用于止损后的平仓复盘；03 版仍用于持仓中途管理。

---

## v1.0.4 — 2026-12-15

### 指标职能分工与决策提速

- **方向只由 EMA 决定**：桥用 H1/M15 的 EMA20/EMA50 与 EMA20 斜率在本地算出唯一 `direction_bias`（BUY/SELL/NEUTRAL），模型只能顺着方向或 HOLD，不能再用其它指标推翻方向；方向未一致或 M15 ADX<18 时直接本地 HOLD，不调用 DeepSeek。
- **每个指标只做自己的事**：EMA9 作回踩/入场参考，EMA21/EMA50 辅助趋势；ADX14 只做趋势强度门槛；MACD 柱与斜率只确认动能；RSI14 只过滤超买超卖（M15 RSI>70 不追多、<30 不追空）；ATR14 只用于 SL/TP 距离；点差与账户状态只看成本与风控。
- 三版桥程序已重新打包 Windows / macOS 版本，EA `.ex5` 未改动。

---

## v1.0.3 — 2026-12-15

### 指标精简

- **三版桥程序发给 DeepSeek 的指标精简**：每个周期只保留 `close`、`ema9`/`ema21`/`ema50`、EMA20 斜率、`macd_hist`、`macd_slope`、`rsi14`、`adx14`、`atr14` 共 10 项；去掉重复的 EMA20、`ema9_slope`、`range10`/`high10`/`low10`、`bars` 等字段，数值统一四舍五入到 2~3 位小数。
- **决策 Prompt 补充字段口径说明**，并明确 `regime_tag` 为本地预判标签；三版 EA 的 `.ex5` 未改动，仅重新打包 Windows / macOS 桥程序。

---

## v1.0.2 — 2026-12-14

### 体验改进

- **三版 EA 输入参数全部改为中文显示**：MT5 的 EA 属性 → 输入参数窗口现在显示中文名称和说明（例如“允许自动交易（总开关，默认关闭）”“固定开仓手数（一单一结）”“单日最大亏损（美元，触发后当天停手）”等），方便不熟悉英文参数名的使用者设置。
- 参数变量名与 `.set` 预设文件保持兼容，原有 `_50USD.set` 预设可直接加载；三版 EA 已重新编译（0 errors / 0 warnings）。

---

## v1.0.1 — 2026-12-14

### 规则调整

- **复盘与数据库改为仅记录止损单**：只有 `exit_reason=SL` 的平仓会进入 DeepSeek 复盘并写入该版本的 `data/memory.db`（`trades` / `lessons`）；**止盈（TP）**、提前平仓、手动平仓等其它出口不调用复盘、不写数据库，桥直接写 `review_ack.json` 解锁下一单。
- 三版桥程序（Windows `.exe` / macOS 可执行文件）已按新规则重新打包，EA 逻辑不变。

---

## v1.0.0 — 2026-12-14

### 交付内容

- **三套独立版本**（分别放在 `01_Classic/`、`02_Hybrid/`、`03_Active/`，每个文件夹各带使用文档）：
  - **01 经典硬止盈止损复盘版**：`deepseek-v4-pro` 定方向与 SL/TP → 硬 SL/TP 走完 → 平仓复盘入库。
  - **02 快慢双层过滤复盘版**：快层 `deepseek-flash` 初筛 + 慢层 `deepseek-v4-pro` 决策/复盘，支持限价回踩单。
  - **03 AI 全程盯盘接管复盘版**：开单 + 持仓中途管理（保本 / 收紧止损 / 提前平仓防抖）+ 硬 SL 兜底 + 平仓双维复盘。
- **Windows / macOS 双平台本机 AI 桥**：已用 PyInstaller 打包为单文件可执行程序（Windows `.exe` 与 macOS arm64 可执行文件），用户无需安装 Python，发布包不含 `.mq5`/`.mqh`/`.py` 源码。
- **API Key 走本机 JSON 配置文件**：各版本桥从自己文件夹的 `config/deepseek_config.json` 读取 `api_key`，不使用本机端口，也无需 MT5 WebRequest 白名单。
- **模型更新**：使用 DeepSeek 官方当前受支持的 `deepseek-flash` 与 `deepseek-v4-pro`，支持 thinking 开关。
- **三版统一加图表面板**：EA 通过 `Comment` 显示桥/Key 状态、最新信号、持仓、SL/TP、复盘锁、当日盈亏与连亏数。
- **安全与风控**：
  - 三版均新增/保留 `EnableTrading`（默认 `false`）与 `AllowRealAccount`（默认 `false`）开关；`AllowRealAccount=false` 时实盘账户拒绝开单。
  - 新增 `USC`（美分账户）支持：金额参数仍按美元计，在 USC 账户自动按 1 USD = 100 USC 换算；其它币种拒绝开单。
  - 修复 03 复盘锁设置时机（先上锁再写平仓文件）；修复 01 下单状态超时恢复（`PendingOpenTimeoutSec`）；修复 02 复盘数值容错。
  - 一单一结硬门禁、硬 SL/TP、固定手数、点差/新闻/时段/日亏/连亏熔断、复盘锁与 SQLite 记忆库。
- **文档**：根目录说明、各版本独立使用文档（Windows + macOS）、风险与安全说明、许可协议、更新日志。

### 已知限制与提示

> [!WARNING]
> - 发布前尚未在 Windows MT5 上完成真实的模拟盘端到端验证；本次已完成离线单测（20/20、26/26、19/19）与 MetaEditor 编译（0 errors / 0 warnings），并对打包后的 Windows / macOS 桥程序做了启动冒烟测试。
> - 打包后的桥程序未做商业代码签名：Windows SmartScreen 可能提示未知发布者；macOS Gatekeeper 可能要求右键打开或移除隔离属性（见各版本 README）。
> - macOS 可执行文件为 Apple Silicon（arm64）版本。
> - 请务必先在模拟账户测试，理解全部风险后再决定是否使用。
