# Windows 安装与运行指南（三版本通用）

> [!CAUTION]
> 请先在**模拟账户**验证后再考虑实盘。EA 默认 `EnableTrading=false`（不交易）、`AllowRealAccount=false`（实盘拒绝开单）。使用前请阅读 [风险与安全.md](风险与安全.md)、[数据库说明.md](数据库说明.md) 与 [LICENSE](LICENSE)。
> **v1.8.1 预设**　随包 50 USD 预设固定 0.06 手，`EnableTrading` 和 `AllowRealAccount` 均为 `true`，含 `FollowMaster=false`、`MaxSlUSD=15.0`、`MaxSpreadPoints=500`、`MaxEntryDriftUSD=1.8`、`SignalMaxAgeSec=90`、`NewsFailOpen=true`、`MaxDailyEntries=8`、冷却 45 分钟/2700 秒（01 另含 `EnableBreakEven=true`、`BreakEvenAtrMult=1.0`、`TimeStopMinutes=30`）。加载后请先核对参数与交易权限；v1.8.1 短线策略/预设尚未在真实 MT5 验证，20+ 交易日回放数据仍有缺口（见 [更新日志](更新日志.md) Known Issues），请先在模拟账户测试。详见 [升级与启动](升级与启动.md) 与 [主副号跟单说明](主副号跟单说明.md)。

本指南适用于 Windows 10/11 + MetaTrader 5。三个版本安装方式相同，只是文件名、魔术号与桥程序名不同；每个版本文件夹内的 `使用说明.md` 也有同样的分步说明。

---

## 一、准备

1. 一台 Windows 10/11 电脑，已安装 **MetaTrader 5**。
2. 一个**模拟账户**（首次必须）。
3. 一个 DeepSeek 开放平台 **API Key**（建议单独建 Key 并设额度上限）。
4. 从 ZIP 解压出 `DeepSeek_EA/` 文件夹到固定位置，例如 `D:\DeepSeek_EA\`。不要只解压单个文件，`config` 和 `data` 文件夹要一起保留。

以 01 版为例，Windows 目录内容：
```text
01_Classic\windows\
├── XAUUSD_Single_Classic_EA.ex5      复制到 MT5 的 MQL5\Experts
├── bridge_classic.exe                本机 AI 桥（免装 Python、无源码）
├── start_bridge.bat                  双击启动桥（首次打开配置）
├── config\deepseek_config.example.json
├── data\memory.db                    桥运行时自动生成
└── logs\                             当天运行日志（自动生成）
```

02 版对应 `XAUUSD_Single_Hybrid_EA.ex5` / `bridge_hybrid.exe`；03 版对应 `XAUUSD_Single_Active_EA.ex5` / `bridge_active.exe`。

---

## 二、安装 EA 到 MT5

1. 打开 MT5 并登录**模拟账户**，打开 **XAUUSD** 图表（美分账户可用 `XAUUSD.c`）。
2. 点击菜单「**文件 → 打开数据文件夹**」。
3. 进入 `MQL5\Experts`。
4. 把选定版本 `windows\XAUUSD_Single_*.ex5` **复制**进去（不是把内容粘贴到图表或 MetaEditor）。
5. 回到 MT5，在「导航器 → EA交易 / 智能交易」空白处右键 →「**刷新**」。
6. 把该 EA 拖到 XAUUSD 图表上。

---

## 三、配置 API Key 并启动桥

1. 双击对应版本的 `windows\start_bridge.bat`。
   - 首次运行会自动把 `config\deepseek_config.example.json` 复制为 `config\deepseek_config.json`，并用记事本打开。
2. 把 `"api_key"` 的值改成你自己的 DeepSeek API Key（`sk-` 开头），保存并关闭记事本。
3. 回到黑色桥窗口（若已关闭，再双击一次 `start_bridge.bat` 或直接双击 `bridge_*.exe`），**保持该窗口一直打开**。
4. 也可以在命令行手动启动排查错误：
   ```bat
   cd /d D:\DeepSeek_EA\01_Classic\windows
   bridge_classic.exe
   ```
5. 不需要配置任何端口，也不需要 MT5 WebRequest 白名单——EA 与本机桥通过**该 MT5 终端自己的本地 `MQL5\Files\ai_v2_*\`** 目录里的 JSON 文件通信（不再使用共享 `Common\Files`），桥只读取本机 `config\deepseek_config.json` 里的 Key。多个 MT5 终端/账户可以同时运行同一个版本：每个终端读写自己的 `MQL5\Files`，桥会自动发现**当前用户**标准 AppData 目录下的多个终端并逐个处理（Roaming/Local 下的 `MetaQuotes\Terminal\<实例>` 及其他品牌 `Terminal\<实例>`）；**便携版/自定义数据目录不会被自动发现**，需设置 `MT5_TERMINAL_FILES` 指向该终端的 `MQL5\Files` 根目录，或使用 `--io-dir`（01 版）/ `--ai-dir`（02、03 版）指向具体通道目录。**同一个版本只运行一个桥进程**（同机所有该版本终端通道由它自动发现）；桥启动时用 `logs/bridge.lock` 单实例文件锁，第二实例会提示并以退出码 2 退出；不要为每个副号另开桥或另填 Key。未启用副号时各终端各自调用 AI；启用主副号跟单后同版本只有主号调用 AI、副号由主号桥分发动作，设置见 [主副号跟单说明](主副号跟单说明.md)。

配置示例（真实 Key 只填在你本机 `deepseek_config.json`，不要放回 `.example` 或发给别人）：
```json
{
  "api_key": "sk-你的DeepSeek密钥",
  "base_url": "https://api.deepseek.com/chat/completions",
  "model": "deepseek-flash",
  "thinking": true
}
```

默认且强制模型（v1.8.1 硬锁定）：全部为 **4.1 Flash = `deepseek-flash`**：01 版 `model = deepseek-flash`（`thinking=false`，`review_thinking=true`）；02 版 `fast_model = deepseek-flash`（`fast_thinking=false`）+ `deep_model = deepseek-flash`（`deep_thinking=false`，`review_thinking=true`；thinking 按层选择）；03 版 `model = deepseek-flash`。v1.8.1 起所有请求强制 `deepseek-flash`，旧配置里的 `deepseek-v4-pro` 会被忽略并强制 flash；配置键保留、无需更换 API Key，但必须替换旧 v1.8.0/旧桥程序并重启（旧桥仍在运行仍会按旧配置调用 v4-pro）。

---

## 四、挂图与面板检查

1. EA 拖到图表后，在图表**左上角**查看状态面板（纯文字 Comment）：桥状态、Key 是否加载、最新信号、持仓与浮盈、SL/TP、复盘锁、今日盈亏、连亏数。
2. 正常应显示「桥在线 / Key 已加载」。若显示不在线：确认桥窗口开着、`windows\config\deepseek_config.json` 已填真实 Key。
3. EA 输入参数都是**中文**（MT5 里右键 EA → 属性 → 输入参数），默认 `允许自动交易（总开关，默认关闭）` 为 false、`允许实盘账户开单（false=拒绝实盘）` 为 false。
4. 确认是**模拟账户**后，把 `允许自动交易` 改为 true，开始观察模拟盘下单、硬 SL/TP、止损复盘与解锁；`允许实盘账户开单` 在测试阶段保持 false。
5. 若使用主副号跟单（v1.8.1）：主号保持 `FollowMaster=false`（默认），副号改为 `true`（中文标签「跟单副号（跟随本版本主号动作，不调用AI）」）；面板会显示 `角色: 主号` 或 `角色: 副号跟单`。同版本必须恰好 1 个主号；有副号时 0 主号或多主号都会停跟（桥日志 `follow_no_master` / `follow_multiple_masters`）。详见 [主副号跟单说明](主副号跟单说明.md)。

---

## 五、数据库与日志在哪

- **位置**：`{版本文件夹}\windows\data\memory.db`（与 `bridge_*.exe` 同级的 `data` 文件夹里）。
- 每个版本和平台各有独立数据库，桥首次访问时自动创建。
- 桥启动后直接使用；如果删掉这个文件，下次启动桥会自动重新创建空数据库。
- 只有**止损（SL）**平仓复盘会写入数据库；止盈及其它平仓不写入。
- 可用 DB Browser for SQLite 打开，或命令行：
  ```bat
  sqlite3 D:\DeepSeek_EA\01_Classic\windows\data\memory.db ".tables"
  sqlite3 D:\DeepSeek_EA\01_Classic\windows\data\memory.db "select * from trades;"
  ```
- 它与 EA↔桥通信目录不同：EA 和桥交换的 `snapshot.json`、`decision.json`、`closed_trade.json`、`review_ack.json`、`bridge_status.json` 等 JSON 文件现在放在**每个 MT5 终端自己的本地 `MQL5\Files\ai_v2_*\`**（Windows 通常 `%APPDATA%\MetaQuotes\Terminal\<终端实例ID>\MQL5\Files\ai_v2_*\`），不再使用共享 `Common\Files`。v1.5.2 起 Windows 只自动发现**当前用户**标准目录（Roaming/Local 下的 `MetaQuotes\Terminal\<实例>` 及其他品牌 `Terminal\<实例>`，可多实例）并逐个终端独立处理，多个终端/账户同时运行也不会抢同一份 `snapshot.json`；不扫描其他用户目录、不调用 PowerShell、不做全盘扫描。**便携版/自定义数据目录必须显式指定**：在启动桥前设置环境变量 `MT5_TERMINAL_FILES` 指向该终端的 `MQL5\Files` 根目录，或使用 `--io-dir`（01 版）/ `--ai-dir`（02、03 版）指向具体通道目录。详见 [数据库说明.md](数据库说明.md) 与 [数据库连接与检查.md](数据库连接与检查.md)（数据库连接与检查方法）。
- **运行日志（v1.5.0 起，v1.5.2 行为）**：当天日志在 `{版本文件夹}\windows\logs\`，文件名 `bridge_YYYYMMDD.txt`（桥）和 `ea_YYYYMMDD.txt`（EA 原始写在 MT5 通道 `MQL5\Files\ai_v2_*\logs\`，桥自动同步到运行包 `logs\`）。UTF-8 无 BOM 纯文本，可用记事本直接打开；**只保留当天**，跨本地日期自动清理旧日志（只删日期有效的旧命名文件，保留备注/非法日期/未来日期/备份，0 字节残留清理；空 EA 日志不同步为空文件）；**不记录 API Key**（仅 `key_configured=yes/no`）、**不记录原始账号/服务器或完整本地路径**，通道/账号使用 SHA-256 截断 16 位十六进制代号（`io_dir`/`account`），异常只记类型，写入前对密钥/路径/账号/自由文本等敏感内容脱敏；日志仍含策略与交易信息，请按敏感材料对待。需要反馈问题时，只需发送当天这两个 txt，详见 [日志说明.md](日志说明.md)。

---

## 六、模拟盘验证清单

- [ ] 桥窗口运行正常、无 API 报错。
- [ ] 面板显示「桥在线 / Key 已加载」。
- [ ] 把「允许自动交易」改为 true 后，仅在模拟账户开单。
- [ ] 每单都带硬 SL/TP；SL 平仓后有复盘并解锁；TP 平仓直接解锁不进库。
- [ ] 场上已有持仓或挂单时不再开新单；同账户同品种只挂一个版本。
- [ ] 日亏/连亏熔断能触发停手。
- [ ] 重启 MT5 和桥后状态能恢复、不重复开单。
- [ ] 打开 `windows\data\memory.db` 能看到 `trades` / `lessons` 表，且只在止损后出现新记录。
- [ ] 打开 `windows\logs\` 能看到当天 `bridge_YYYYMMDD.txt` 与 `ea_YYYYMMDD.txt`，记事本可读且不含 API Key、原始账号/服务器或完整本地路径（账号/通道为哈希代号）。
- [ ] 若启用主副号跟单：同版本仅一个桥进程、恰好一个主号（`FollowMaster=false`）其余副号（`FollowMaster=true`）；副号面板显示「角色: 副号跟单」；主号真实开仓/平仓后副号跟随，副号拒单或离线时只记 `FOLLOW` / `FOLLOW_REJECT` 日志且不补开不追单（副号不写复盘锁/不写库）。

---

## 七、常见问题

| 现象 | 排查 |
| :--- | :--- |
| 桥窗口一闪而过 / 提示配置文件错误 | 确认 `config\deepseek_config.json` 存在且 `api_key` 为真实 Key（不是空或 `YOUR_DEEPSEEK_API_KEY`）；在命令行运行 `bridge_*.exe` 看具体报错 |
| DeepSeek 返回 401 / 额度错误 | 检查 JSON 中 `api_key` 是否正确、DeepSeek 账户余额/额度 |
| 面板显示桥不在线 | 桥窗口被关了；重新双击 `start_bridge.bat` 并保持运行 |
| `.ex5` 拖不进图表 / 找不到 EA | 先复制进 MT5 数据文件夹的 `MQL5\Experts`，再在导航器右键「刷新」；不能把文件内容粘贴到图表 |
| EA 不下单 | 确认模拟账户且 `EnableTrading=true`；检查是否在新闻过滤、禁开时段、连亏冷却、点差过滤中；`WAIT`（无有效 SCALP/RANGE 事件或数据不足）或复盘锁期间为 HOLD，v1.8.1 合格 SCALP 五形态事件（普通 55/亚盘 65）优先于 WAIT，RANGE 按高抛低吸/突破规则寻找短线入场；`NewsFailOpen=true` 时日历不可用不会永久停开 |
| 日志反复 `trade_session_block` | 旧版在无交易时段表时误判休市；升级 v1.0.6+（仅 `SYMBOL_TRADE_MODE_FULL` + 有效新鲜报价 ≤29 秒回退，01 日志去重）；仍出现则检查交易模式或报价是否超时 |
| 数据库找不到 | 在 `windows\data\memory.db`（不在 MT5 通信目录；本地 MQL5\Files 只放 JSON 通信文件）；删除后启动桥会自动重建 |
| 日志出现 `拒绝信号 ...: spread_limit(spread=... max=...)` | 当前点差超过 `MaxSpreadUSD`（EA 侧为静态美元优先上限，`MaxSpreadPoints=500` 兼容 3 位报价；ATR 动态点差上限 1.50 仅在 Python 桥生效）；预设默认 0.80，实盘剧烈波动时可在预设/输入参数里谨慎调整，不要设得过大 |
| 日志出现 `拒绝信号 ...: entry_drift_limit(drift=... max=...)` | 桥生成信号到 EA 下单之间价格波动超过 `MaxEntryDriftUSD`（预设 1.8；桥侧 Python 动态漂移 `min(2.50,max(1.80,0.35×ATR))`，EA 侧按输入静态 1.8 校验），可适度调整但不要过大 |
| 日志出现 `拒绝信号 ...: risk_reward_or_stop_level` | 实价与决策价偏离导致 SL/TP 距离/盈亏比不满足约束；v1.2.0 已为 SL/TP 预留 1.2 USD 缓冲，请确认 EA 和桥都换成了新版 |
| 日志出现 `拒绝信号 ...: news_filter_calendar_unavailable` | MT5 取不到经济日历数据；等日历加载/检查终端联网，或临时把 `UseNewsFilter` 设为 `false` 再测试 |
| 日志出现 `拒绝信号 ...: review_lock / position_or_order_open / loss_cooldown / daily_loss_limit` | 分别表示还在等上一单复盘解锁、已有持仓或挂单、连亏冷却中、或达到单日最大亏损，属正常风控 |
| 桥窗口提示「未发现正在运行的 EA 通道」 | 先确认 MT5 已打开、对应 EA 已挂图并写好 `snapshot.json`。v1.5.2 起 Windows 只自动发现当前用户标准 AppData 目录下的 MT5 实例；**便携版或自定义数据目录需手动指定**：在启动桥前设置环境变量 `MT5_TERMINAL_FILES` 指向该终端的 `MQL5\Files` 根目录（在 MT5 菜单「文件 → 打开数据文件夹」→ `MQL5\Files` 可看到路径），或使用 `--io-dir`（01 版）/ `--ai-dir`（02、03 版）指向具体通道目录；不调用 PowerShell、不做全盘扫描 |
| 日志只有 EA loaded，没有任何下单/拒单日志 | 先确认点的是「专家」页；然后确认该 MT5 终端对应的 `MQL5\Files\ai_v2_*` 有最新 `snapshot.json`、桥窗口正在运行且显示匹配的终端路径；每个 MT5 终端都需要复制新版 `.ex5` 并重新拖到图表，且不要同时开着旧版桥 |
| 找不到日志 / 日志只有一天 | 看 `windows\logs\` 当天的 `bridge_YYYYMMDD.txt` 与 `ea_YYYYMMDD.txt`（桥自动同步 EA 日志）；日志只保留当天，跨天会自动删旧文件。当天文件不存在时确认桥已启动、EA 已挂图并运行过，详见 [日志说明.md](日志说明.md) |
| 副号不跟单 / 角色不对 | 确认主号 `FollowMaster=false`、副号 `FollowMaster=true`，同版本恰好 1 个主号且同机只开一个该版本桥（桥 START 不记角色；看 EA START `FollowMaster=...`、EA 面板角色与桥 `FOLLOW` 日志 `follow_written` / `follower_idle` / `follow_no_master` / `follow_multiple_masters`）；主副号需同机同版本同券商同品种（XAUUSD 后缀一致），详见 [主副号跟单说明](主副号跟单说明.md) |
| SmartScreen 提示未知发布者 | 点「更多信息 → 仍要运行」；未签名程序的正常提示 |

更多内容见各版本 `使用说明.md`、[主副号跟单说明.md](主副号跟单说明.md)、[数据库说明.md](数据库说明.md)、[日志说明.md](日志说明.md)、[风险与安全.md](风险与安全.md)。
