# macOS 安装与运行指南（三版本通用）

> [!CAUTION]
> 请先在**模拟账户**验证后再考虑实盘。EA 默认 `EnableTrading=false`、`AllowRealAccount=false`。使用前请阅读 [风险与安全.md](风险与安全.md)、[数据库说明.md](数据库说明.md) 与 [LICENSE](LICENSE)。
> **v1.8.1 预设**　随包 50 USD 预设固定 0.06 手，`EnableTrading` 和 `AllowRealAccount` 均为 `true`，含 `FollowMaster=false`、`MaxSlUSD=15.0`、`MaxSpreadPoints=500`、`MaxEntryDriftUSD=1.8`、`SignalMaxAgeSec=90`、`NewsFailOpen=true`、`MaxDailyEntries=8`、冷却 45 分钟/2700 秒（01 另含 `EnableBreakEven=true`、`BreakEvenAtrMult=1.0`、`TimeStopMinutes=30`）。加载后请先核对参数与交易权限；v1.8.1 短线策略/预设尚未在真实 MT5 验证，20+ 交易日回放数据仍有缺口（见 [更新日志](更新日志.md) Known Issues），请先在模拟账户测试。详见 [升级与启动](升级与启动.md) 与 [主副号跟单说明](主副号跟单说明.md)。

本指南适用于 macOS + MetaTrader 5。三个版本流程一致，只是文件名、桥程序名不同。随包的 macOS 桥是 **Apple Silicon（arm64）** 可执行文件；Intel Mac 不能直接运行。

---

## 一、准备

1. Apple Silicon Mac，已安装 Mac 版 MetaTrader 5。
2. 一个**模拟账户**（首次必须）。
3. DeepSeek 开放平台 **API Key**。
4. 把 `DeepSeek_EA/` 解压到固定位置，例如 `~/DeepSeek_EA/`（保留 `config` 与 `data` 文件夹）。

以 01 版为例：
```text
01_Classic/mac/
├── XAUUSD_Single_Classic_EA.ex5     复制到 MT5 的 MQL5/Experts
├── bridge_classic                   macOS（arm64）本机 AI 桥
├── start_bridge.command             双击/右键打开启动桥
├── config/deepseek_config.example.json
├── data/memory.db                   桥运行时自动生成
└── logs/                            当天运行日志（自动生成）
```

02 版对应 `XAUUSD_Single_Hybrid_EA.ex5` / `bridge_hybrid`；03 版对应 `XAUUSD_Single_Active_EA.ex5` / `bridge_active`。

---

## 二、安装 EA 到 MT5

1. 打开 Mac 版 MT5，登录**模拟账户**，打开 **XAUUSD** 图表。
2. 菜单「**文件 → 打开数据文件夹**」，进入 `MQL5/Experts`。
   - 典型路径：`~/Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/Program Files/MetaTrader 5/MQL5/Experts`，用菜单打开最稳妥。
3. 把 `mac/` 下的 `XAUUSD_Single_*.ex5` 复制进去。
4. 回到 MT5「导航器」右键「刷新」，把 EA 拖到 XAUUSD 图表。

---

## 三、配置 API Key 并启动桥

1. 在 Finder 进入对应版本 `mac/` 文件夹，双击 `start_bridge.command`。
   - 首次运行会自动把 `config/deepseek_config.example.json` 复制为 `config/deepseek_config.json` 并用文本编辑打开。
2. 把 `"api_key"` 改成自己的 DeepSeek API Key，保存并关闭。
3. 再双击 `start_bridge.command`；或在终端运行：
   ```bash
   cd ~/DeepSeek_EA/01_Classic/mac
   chmod +x bridge_classic start_bridge.command
   ./start_bridge.command
   ```
4. **保持终端/桥窗口开着**。
5. 若被 macOS 拦截（「无法打开，因为来自身份不明的开发者」）：
   - Finder 里右键 `start_bridge.command` / `bridge_*` → **打开 → 仍要打开**；
   - 或终端执行：
     ```bash
     cd ~/DeepSeek_EA/01_Classic/mac
     xattr -dr com.apple.quarantine .
     chmod +x bridge_classic start_bridge.command
     ```
6. 不需要端口或 MT5 WebRequest 白名单；桥只读本地 `config/deepseek_config.json`。**同一个版本只运行一个桥进程**（同机该版本所有 MT5 终端通道由它自动发现，共享一份配置/API Key；不要为每个副号另开桥或另填 Key）；桥启动时用 `logs/bridge.lock` 单实例文件锁，第二实例会提示并以退出码 2 退出。默认且强制模型（v1.8.1 硬锁定）：全部为 **4.1 Flash = `deepseek-flash`**：01 版 `model = deepseek-flash`（`thinking=false`，`review_thinking=true`）；02 版 `fast_model = deepseek-flash`（`fast_thinking=false`）+ `deep_model = deepseek-flash`（`deep_thinking=false`，`review_thinking=true`；thinking 按层选择）；03 版 `model = deepseek-flash`。v1.8.1 起所有请求强制 `deepseek-flash`，旧配置里的 `deepseek-v4-pro` 会被忽略并强制 flash；配置键保留、无需更换 API Key，但必须替换旧 v1.8.0/旧桥程序并重启（旧桥仍在运行仍会按旧配置调用 v4-pro）。启用主副号跟单的设置见 [主副号跟单说明](主副号跟单说明.md)。

---

## 四、挂图与面板检查

1. 图表左上角状态面板应显示：桥状态、Key 是否加载、最新信号、持仓与浮盈、SL/TP、复盘锁、今日盈亏、连亏数。
2. EA 输入参数均为中文：默认 `允许自动交易（总开关，默认关闭）`=false、`允许实盘账户开单（false=拒绝实盘）`=false。
3. 确认模拟账户后，把「允许自动交易」改为 true 测试；`AllowRealAccount` 保持 false。
4. 若使用主副号跟单（v1.8.1）：主号保持 `FollowMaster=false`（默认），副号改为 `true`（中文标签「跟单副号（跟随本版本主号动作，不调用AI）」）；面板显示 `角色: 主号` 或 `角色: 副号跟单`。同版本必须恰好 1 个主号；有副号时 0 主号或多主号都会停跟（桥日志 `follow_no_master` / `follow_multiple_masters`）。详见 [主副号跟单说明](主副号跟单说明.md)。

---

## 五、数据库与日志在哪

- **位置**：`{版本文件夹}/mac/data/memory.db`（与 `bridge_*` 同级的 `data` 文件夹）。
- 每版独立，桥首次访问时自动建库。
- 只有**止损（SL）**平仓复盘会写入；止盈及其它平仓不写库。
- 查看方式：
  ```bash
  cd ~/DeepSeek_EA/01_Classic/mac
  sqlite3 data/memory.db ".tables"
  sqlite3 data/memory.db "select * from trades;"
  ```
  也可用 DB Browser for SQLite 打开。
- 它与 EA↔桥通信目录不同：桥与 EA 交换的 `snapshot.json`、`decision.json`、`closed_trade.json`、`review_ack.json`、`bridge_status.json` 现在放在**每个 MT5 终端自己的本地 `MQL5/Files/ai_v2_*`**（本机便携版通常 `~/Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/Program Files/MetaTrader 5/MQL5/Files/ai_v2_*/`；标准 Wine 终端在 `~/Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/users/user/AppData/Roaming/MetaQuotes/Terminal/<终端实例ID>/MQL5/Files/ai_v2_*/`），不再使用共享 `Common/Files`。桥会自动发现**当前用户**的 Wine/CrossOver 常见终端目录并逐个处理；如果你的 MT5 路径特殊，可设置环境变量 `MT5_TERMINAL_FILES` 指向该终端的 `MQL5/Files` 根目录，或使用 `--io-dir`（01 版）/ `--ai-dir`（02、03 版）指向具体通道目录。详见 [数据库说明.md](数据库说明.md) 与 [数据库连接与检查.md](数据库连接与检查.md)（数据库连接与检查方法）。
- **运行日志（v1.5.0 起，v1.5.2 行为）**：当天日志在 `{版本文件夹}/mac/logs/`，文件名 `bridge_YYYYMMDD.txt`（桥）和 `ea_YYYYMMDD.txt`（EA 原始写在 MT5 通道 `MQL5/Files/ai_v2_*/logs/`，桥自动同步到运行包 `logs/`）。UTF-8 无 BOM 纯文本，可用文本编辑/记事本直接打开；**只保留当天**，跨本地日期自动清理旧日志（只删日期有效的旧命名文件，保留备注/非法日期/未来日期/备份，0 字节残留清理；空 EA 日志不同步为空文件）；**不记录 API Key**（仅 `key_configured=yes/no`）、**不记录原始账号/服务器或完整本地路径**，通道/账号使用 SHA-256 截断 16 位十六进制代号（`io_dir`/`account`），异常只记类型，写入前对密钥/路径/账号/自由文本等敏感内容脱敏；日志仍含策略与交易信息，请按敏感材料对待。需要反馈问题时，只需发送当天这两个 txt，详见 [日志说明.md](日志说明.md)。

---

## 六、模拟盘验证清单

- [ ] 桥终端运行正常、无 API 报错。
- [ ] 面板显示「桥在线 / Key 已加载」。
- [ ] 模拟账户把「允许自动交易」改为 true 后能正常开单。
- [ ] 每单带硬 SL/TP；SL 平仓后复盘解锁，TP 平仓直接解锁。
- [ ] 有持仓/挂单时不重复开单；同账户同品种只挂一个版本。
- [ ] 日亏/连亏熔断生效；重启后能恢复状态。
- [ ] `mac/data/memory.db` 中只在止损平仓后出现新记录。
- [ ] `mac/logs/` 中有当天 `bridge_YYYYMMDD.txt` 与 `ea_YYYYMMDD.txt`，文本可读且不含 API Key、原始账号/服务器或完整本地路径（账号/通道为哈希代号）。
- [ ] 若启用主副号跟单：同版本仅一个桥进程、恰好一个主号（`FollowMaster=false`）其余副号（`FollowMaster=true`）；副号面板显示「角色: 副号跟单」；主号真实开仓/平仓后副号跟随，副号拒单或离线时只记 `FOLLOW` / `FOLLOW_REJECT` 日志且不补开不追单（副号不写复盘锁/不写库）。

---

## 七、常见问题

| 现象 | 排查 |
| :--- | :--- |
| 双击提示未验证开发者 | 右键 → 打开 → 仍要打开；或 `xattr -dr com.apple.quarantine .` |
| 桥窗口报配置文件错误 | 确认 `mac/config/deepseek_config.json` 存在且 `api_key` 已填真实 Key |
| 提示无法执行 / Permission denied | 终端执行 `chmod +x bridge_* start_bridge.command` |
| 面板显示桥不在线 | 桥终端窗口是否还开着；确认配置文件名是 `deepseek_config.json` |
| EA 不下单 | 模拟账户、`EnableTrading=true`；检查新闻/禁开时段/连亏冷却/点差；`WAIT`（无有效 SCALP/RANGE 事件或数据不足）或复盘锁期间 HOLD，v1.8.1 合格 SCALP 五形态事件（普通 55/亚盘 65）优先于 WAIT，RANGE 会按高抛低吸/突破规则寻找短线入场；`NewsFailOpen=true` 时日历不可用不会永久停开 |
| 找不到数据库 | 在 `mac/data/memory.db`，不在 MT5 通信目录（本地 MQL5/Files 只放 JSON 通信文件）；删除后启动桥会自动重建空库 |
| 找不到日志 / 日志只有一天 | 看 `mac/logs/` 当天的 `bridge_YYYYMMDD.txt` 与 `ea_YYYYMMDD.txt`（桥自动同步 EA 日志）；日志只保留当天，跨天会自动删旧文件。当天文件不存在时确认桥已启动、EA 已挂图并运行过，详见 [日志说明.md](日志说明.md) |
| 副号不跟单 / 角色不对 | 确认主号 `FollowMaster=false`、副号 `FollowMaster=true`，同版本恰好 1 个主号且同机只开一个该版本桥（桥 START 不记角色；看 EA START `FollowMaster=...`、EA 面板角色与桥 `FOLLOW` 日志 `follow_written` / `follower_idle` / `follow_no_master` / `follow_multiple_masters`）；主副号需同机同版本同券商同品种（XAUUSD 后缀一致），详见 [主副号跟单说明](主副号跟单说明.md) |

更多见各版本 `使用说明.md`、[主副号跟单说明.md](主副号跟单说明.md)、[数据库说明.md](数据库说明.md)、[日志说明.md](日志说明.md)、[风险与安全.md](风险与安全.md)。
