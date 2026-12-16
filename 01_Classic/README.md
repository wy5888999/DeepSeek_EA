# 01 经典硬止盈止损复盘版 · 完整使用文档

> 所属项目：[DeepSeek EA 三版本公开版](../README.md)  
> 安装前请先看：[安全与交易风险说明](../RISK_AND_SECURITY.md)、[数据库说明](../DATABASE.md)、[许可协议](../LICENSE)

**版本概览**：三版中最简洁的基线版：桥本地用 H1/M15 的 EMA20/50 与 EMA20 斜率判断方向，方向一致时用 M5 ATR 计算止损止盈并直接下市价单；持仓期间不干预，由服务器端硬 SL/TP 走完；只有止损平仓会触发 DeepSeek 复盘并写入数据库，止盈直接解锁进入下一单。

| 项目 | 内容 |
| :--- | :--- |
| 文件夹 | `01_Classic/` |
| EA 文件 | `XAUUSD_Single_Classic_EA.ex5` |
| 本机桥 | Windows `bridge_classic.exe` / macOS `bridge_classic`（Apple Silicon arm64） |
| 魔术号 | `201` |
| EA↔桥 文件目录 | MT5 本地数据目录 `MQL5\Files\ai_v2_classic\`（每个终端独立；桥自动发现，无需手动设置） |
| 数据库 | 本版本平台文件夹下 `data\memory.db`（Windows）或 `data/memory.db`（macOS） |
| 模型使用 | DeepSeek `deepseek-v4-pro`（thinking 开），仅用于**止损平仓后的复盘**（开仓方向与 SL/TP 已由桥本地按 EMA+ATR 直接生成，不调用模型开仓）。 |

## 本版本特殊规则

- 开仓决策：桥每 15 秒检查一次快照，H1 与 M15 的 EMA20/50 和 EMA20 斜率同向（多/空）才产生方向，否则 HOLD。
- 止损止盈：按 M5 ATR14 自动计算（约 1.2 倍 ATR，限制在 2.5~8.0 美元，盈亏比至少 1.5，保留 2 位小数）。
- 持仓中途：不干预；可选机械推保本 `EnableBreakEven` 默认关闭。
- 下单类型：市价单。

---

## 一、文件夹里有什么

```text
01_Classic/
├── README.md                                本使用文档
├── windows/
│   ├── XAUUSD_Single_Classic_EA.ex5                 复制到 MT5 的 MQL5\Experts
│   ├── bridge_classic.exe                               Windows 本机 AI 桥（免装 Python、无源码）
│   ├── start_bridge.bat                           双击启动桥；首次自动生成配置并打开记事本
│   ├── config/deepseek_config.example.json        配置模板
│   └── data/memory.db                             已初始化的空数据库（SQLite，0 条记录）
└── mac/
    ├── XAUUSD_Single_Classic_EA.ex5                 复制到 MT5 的 MQL5/Experts
    ├── bridge_classic                                    macOS（Apple Silicon arm64）本机 AI 桥
    ├── start_bridge.command                       双击/右键启动桥
    ├── config/deepseek_config.example.json        配置模板
    └── data/memory.db                             已初始化的空数据库（SQLite，0 条记录）
```

> 三个版本都有独立的魔术号与信号目录，**同一账户、同一品种不要同时挂载多个版本**，否则会各开各的单。请一次只运行一个版本。

---

## 二、Windows 安装与运行（一步步）

### 1. 解压并把文件夹放在固定位置
把压缩包解压到例如 `D:\DeepSeek_EA\01_Classic\`（避免放在临时目录，后面需要保留 `config` 和 `data` 文件夹）。

### 2. 安装 EA 到 MT5
1. 打开 Windows 版 **MetaTrader 5**，登录**模拟账户**，打开 **XAUUSD**（或你券商的 `XAUUSD.c` 美分账户）图表。
2. MT5 菜单点击「**文件 → 打开数据文件夹**」。
3. 在弹出的终端数据目录中进入 `MQL5\Experts`。
4. 把 `windows\XAUUSD_Single_Classic_EA.ex5` **复制**到 `MQL5\Experts` 目录里（是复制文件到文件夹，不是把源码/内容粘贴到图表或 MetaEditor）。
5. 回到 MT5，在左侧「导航器 → EA交易 / 智能交易」空白处右键选择「**刷新**」，就能看到 `XAUUSD_Single_Classic_EA.ex5`。
6. 把它**拖到 XAUUSD 图表**上，在弹出窗口先点「确定」/保持默认参数（先观察）。

### 3. 配置 DeepSeek API Key
1. 双击 `windows\start_bridge.bat`。
   - 首次运行会自动把 `config\deepseek_config.example.json` 复制为 `config\deepseek_config.json`，并用记事本打开。
2. 把 `"api_key"` 的值改成你自己的 DeepSeek API Key（`sk-` 开头），保存并关闭记事本。
3. 等待黑色命令行窗口继续运行；如果窗口关闭或没启动，再次双击 `start_bridge.bat`（或直接双击 `windows\bridge_classic.exe`）。
4. **保持桥窗口一直开着**，不要关闭。
   - 如果提示 `配置文件错误` 或窗口一闪而过：确认 `windows\config\deepseek_config.json` 存在，且 `api_key` 已填真实 Key（`YOUR_DEEPSEEK_API_KEY` / 空字符串不算）。
   - 手动在命令行排查：
     ```bat
     cd /d 你的解压目录\01_Classic\windows
     bridge_classic.exe
     ```
5. 模型等其它配置保持示例默认即可；以后 DeepSeek 更新模型名时，直接修改 `config\deepseek_config.json` 里的 `model` 字段，不需要重新下载程序。

> **不需要端口、不需要设置 MT5 WebRequest 白名单**：EA 与本机桥通过该 MT5 终端自己的本地 `MQL5\Files\ai_v2_classic\` 目录里的 JSON 文件通信（不再使用共享 `Common\Files`），桥只读取本机 `config\deepseek_config.json`。多个 MT5 终端/账户可同时运行同一个版本，桥会自动发现本机所有终端目录并逐个独立处理。

### 4. 挂图后检查面板
EA 拖到图表后，图表**左上角**会出现状态文字（`Comment` 面板）：
- 桥 / Key 状态：应显示「桥在线 / Key 已加载」；
- 最新信号、持仓与浮盈、SL/TP、复盘锁、今日盈亏、连亏数。

如果显示桥不在线或 Key 未加载：检查桥窗口是否在运行、`windows\config\deepseek_config.json` 是否填了真实 Key。

### 5. 在模拟账户开启交易测试
1. 在图表上双击 EA（或右键 → 属性 → 输入参数），参数名称都是**中文**（例如「允许自动交易（总开关，默认关闭）」「允许实盘账户开单（false=拒绝实盘）」「固定开仓手数」等）。
2. 默认 `EnableTrading=false`（不交易）、`AllowRealAccount=false`（实盘账户拒绝开单）。
3. 确认模拟账户后把 **`EnableTrading`** 改为 `true`，观察开单、硬 SL/TP、止损复盘、面板刷新。
4. **不要**在没测试前把 `AllowRealAccount` 改成 `true`；若以后确实要在实盘使用，需同时把 `EnableTrading=true` 且 `AllowRealAccount=true`，风险自负。

### 6. Windows 数据库在哪、怎么看
- 路径：`01_Classic\windows\data\memory.db`（与 `windows\bridge_classic.exe` 同级目录下的 `data` 文件夹）。
- 发布包已内置该文件（已初始化表结构、**0 条记录**）；桥启动后直接使用；若你删除了它，桥启动时会自动重建空库。
- 用 **DB Browser for SQLite** 打开，或命令行：
  ```bat
  sqlite3 windows\data\memory.db "select * from trades;"
  sqlite3 windows\data\memory.db "select * from lessons;"
  ```
- 只有**止损（SL）**平仓后的复盘结果会写入这个库；止盈及其它平仓不写库。
- 它**不在 MT5 通信目录里**：EA 与桥交换的 `snapshot.json`、`decision.json`、`closed_trade.json`、`review_ack.json`、`bridge_status.json` 等 JSON 文件现在放在**该终端自己的本地 `MQL5\Files\ai_v2_classic\`**（Windows 通常 `%APPDATA%\MetaQuotes\Terminal\<终端实例ID>\MQL5\Files\ai_v2_classic\`），不再使用共享 `Common\Files`。桥会自动发现本机所有 MT5 终端并对每个终端分别处理。

---

## 三、macOS 安装与运行（一步步）

> `mac/` 下的 `bridge_classic` 是 **Apple Silicon（arm64）** 可执行文件；未做 Apple 公证/签名，首次打开可能被 Gatekeeper 拦截。Intel Mac 不能直接运行该 arm64 程序。

### 1. 解压并放好文件夹
解压到例如 `~/DeepSeek_EA/01_Classic/`（保留 `config` 与 `data` 文件夹）。

### 2. 安装 EA 到 MT5
1. 打开 Mac 版 **MetaTrader 5**，登录**模拟账户**，打开 **XAUUSD** 图表。
2. MT5 菜单「**文件 → 打开数据文件夹**」，进入 `MQL5/Experts`（Mac 版 MT5 通常位于 `~/Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/Program Files/MetaTrader 5/MQL5/Experts`，用菜单打开最稳妥）。
3. 把 `mac/XAUUSD_Single_Classic_EA.ex5` 复制进去。
4. 回到 MT5「导航器」右键「刷新」，把 `XAUUSD_Single_Classic_EA.ex5` 拖到 XAUUSD 图表。

### 3. 配置 API Key
1. 双击 `mac/start_bridge.command`。首次会自动从 `config/deepseek_config.example.json` 复制生成 `config/deepseek_config.json` 并用文本编辑器打开。
2. 把 `"api_key"` 改成你自己的 DeepSeek API Key，保存并关闭编辑器。
3. 再次双击 `mac/start_bridge.command`（或在终端运行 `./bridge_classic`），**保持终端/桥窗口一直开着**。
4. 若双击提示「无法打开，因为来自身份不明的开发者」：
   - Finder 里**右键点击 `start_bridge.command` / `bridge_classic` → 打开 → 仍要打开**；
   - 或在终端执行：
     ```bash
     cd 你的解压目录/01_Classic/mac
     xattr -dr com.apple.quarantine .
     chmod +x bridge_classic start_bridge.command
     ./start_bridge.command
     ```
5. 如果终端提示配置文件错误：确认 `mac/config/deepseek_config.json` 存在且已把 `api_key` 换成真实 Key。

### 4. 挂图与检查面板
同 Windows：图表左上角应显示「桥在线 / Key 已加载」、最新信号、持仓、SL/TP、复盘锁、今日盈亏、连亏数；默认 `EnableTrading=false`、`AllowRealAccount=false`，模拟账户测试时把 `EnableTrading` 改为 `true`。

### 5. 文件目录与容错
- 桥会自动查找 Mac 版 MT5 的共享目录：
  ```text
  ~/Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/Program Files/MetaTrader 5/MQL5/Files/ai_v2_classic/
  （标准 Wine 终端：~/Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/users/user/AppData/Roaming/MetaQuotes/Terminal/<终端实例ID>/MQL5/Files/ai_v2_classic/）
  ```
- 每个 MT5 终端实例都读写自己本地 `MQL5/Files/ai_v2_classic/`，互不共享；桥会自动扫描本机所有终端目录并逐个处理。如果 MT5 是便携/自定义数据目录未被自动发现，可在启动前设置环境变量 `MT5_TERMINAL_FILES` 指向该终端的 `MQL5/Files` 目录，或在终端使用 `--io-dir`/`--ai-dir`（具体参数可运行 `bridge_classic --help`）。

### 6. macOS 数据库在哪、怎么看
- 路径：`01_Classic/mac/data/memory.db`（与 `mac/bridge_classic` 同级目录下的 `data` 文件夹）。
- 发布包已内置初始化好的空库（0 条记录）；桥启动直接使用；删除后启动桥会自动重建。
- 查看方式：用 DB Browser for SQLite 打开，或在终端：
  ```bash
  cd 你的解压目录/01_Classic/mac
  sqlite3 data/memory.db ".tables"
  sqlite3 data/memory.db "select * from trades;"
  ```
- 同样只有**止损（SL）**平仓复盘会写入；它与 MT5 本地 MQL5/Files 里的 JSON 通信文件不是同一个位置。

---

## 四、参数与账户说明

- **账户币种**：支持 `USD` 与 `USC`（美分账户）；所有金额类参数按**美元**填写，程序在 USC 账户自动按 1 USD = 100 USC 换算。其它币种账户会被拒绝开单。
- **常用中文参数**（EA 属性 → 输入参数）：
  - `允许自动交易（总开关，默认关闭）` / `允许实盘账户开单（false=拒绝实盘）`
  - `固定开仓手数（一单一结）` / `最大单笔手数上限`
  - `最小止损距离（美元价格，≥2.5）` / `最大止损距离（美元价格，≤8.0）` / `最小盈亏比（≥1.2）`
  - `单日最大亏损（美元，触发后当天停手）` / `最大连续亏损单数（触发冷却）` / `连亏后冷却时间`
  - `最大点差（点 / 美元）`、`最大入场滑点偏离（美元）`、`AI信号最大有效期（秒）`、`行情快照写入间隔（秒）`
  - `启用美国高影响新闻过滤`、`新闻公布前/后禁开（分钟）`、`启用每日禁开时段`
  - 03 版另有：`最短持仓时间（秒，期间禁止AI提前平仓）`、`最大允许滑点（点）`
- **交易时段门禁说明**：01/03 版优先按经纪商交易时段表判断开仓；如果经纪商不提供时段表（例如部分 `XAUUSD.c` 美分账户），仅当品种交易模式为 `FULL` 且报价有效、新鲜（≤29 秒）时回退放行；有明确时段表且当前不在时段内的仍会拦截。

---

## 五、常见问题

| 现象 | 排查 |
| :--- | :--- |
| 双击桥一闪而过 / 提示配置文件错误 | 确认 `config` 里的 `deepseek_config.json` 已存在且 `api_key` 是真实 Key；在命令行/终端运行可看具体报错 |
| 面板显示桥不在线或 Key 未加载 | 桥窗口是否还开着；配置文件名是否为 `deepseek_config.json`（不是 `.example.json`）；EA 与桥是否来自同一个版本文件夹 |
| `.ex5` 拖不进图表 / 找不到 EA | 必须先把 `.ex5` 复制到 MT5 的 `MQL5/Experts` 目录，再在导航器右键「刷新」；不能把文件内容粘贴到图表 |
| EA 不下单 | 确认是模拟账户；默认 `EnableTrading=false`，需在输入参数里改为 `true`；检查是否被新闻过滤/禁开时段/连亏冷却/点差过滤拦截 |
| 日志反复出现 `trade_session_block` | 旧版 EA 在无时段表时可能误判休市；v1.0.6 起已修复（仅 `SYMBOL_TRADE_MODE_FULL` + 有效新鲜报价回退，且 01 日志去重）；若仍有，检查交易模式是否非 FULL 或报价过期 |
| 数据库文件不见了 | 看本版本桥程序同级的 `data/memory.db`（不在 MT5 通信目录）；删除后启动桥会自动重建空库 |
| Windows 提示未知发布者 / SmartScreen | 点「更多信息 → 仍要运行」（未签名程序正常提示） |
| macOS 提示无法打开 | 右键 → 打开，或 `xattr -dr com.apple.quarantine .` |
| 一直没信号 | 检查桥终端输出、API Key 是否有额度、EMA 方向是否一致（不一致会 HOLD）、新闻/禁开时段/连亏冷却/点差过滤等 |

更多风险说明：[../RISK_AND_SECURITY.md](../RISK_AND_SECURITY.md)；数据库详细说明：[../DATABASE.md](../DATABASE.md)；许可：[../LICENSE](../LICENSE)。

---

## 六、免责声明

本软件按「现状」提供，不构成投资建议，不保证盈利；交易可能导致本金损失。请在模拟账户充分测试并自行承担全部使用风险。完整条款见 [../LICENSE](../LICENSE)。
