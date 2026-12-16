# DeepSeek EA · XAUUSD 一单一结 + DeepSeek 复盘（v1.2.0 公开发行二进制版）

面向 **MetaTrader 5 (MT5)** 的 XAUUSD（黄金）自动交易 EA，包含 **三个独立版本**。每套版本都遵循「**一单一结 + 硬止损/硬止盈 + 止损后 DeepSeek 复盘 + SQLite 记忆库**」，随附打包好的 Windows 与 macOS 本机 AI 桥程序（**用户无需安装 Python，发布包不含任何源码**）。

> [!CAUTION]
> **本软件涉及真实资金交易，不构成投资建议，不保证盈利。** 尚未经过实际模拟账户长期验证，请务必先在**模拟账户**测试。EA 默认 `EnableTrading=false`（不交易）且 `AllowRealAccount=false`（实盘账户拒绝开单）。使用前请完整阅读 [RISK_AND_SECURITY.md](RISK_AND_SECURITY.md)、[DATABASE.md](DATABASE.md) 与 [LICENSE](LICENSE)。

---

## 文档导航（安装、数据库都在这里）

| 文档 | 内容 |
| :--- | :--- |
| [**INSTALL_WINDOWS.md**](INSTALL_WINDOWS.md) | Windows 安装与运行完整步骤（含数据库位置） |
| [**INSTALL_MAC.md**](INSTALL_MAC.md) | macOS 安装与运行完整步骤（含数据库位置） |
| [**DATABASE.md**](DATABASE.md) | **数据库在哪、表结构、何时写入、如何查看/备份** |
| [**DATABASE_CONNECT.md**](DATABASE_CONNECT.md) | **如何用 DB Browser / sqlite3 / Python 打开数据库并验证连接成功** |
| [**VERSIONS.md**](VERSIONS.md) | 三个版本的区别与选择建议 |
| [**RISK_AND_SECURITY.md**](RISK_AND_SECURITY.md) | API Key 安全与实盘风险 |
| [CHANGELOG.md](CHANGELOG.md) | 版本更新记录 |
| [LICENSE](LICENSE) | 无源码二进制发行许可 |
| 各版本使用文档 | [01_Classic/README.md](01_Classic/README.md) · [02_Hybrid/README.md](02_Hybrid/README.md) · [03_Active/README.md](03_Active/README.md) |

---

## 三个版本

| 文件夹 | 版本 | 当前核心机制（v1.0.5+） |
| :--- | :--- | :--- |
| [**01_Classic**](01_Classic/README.md) | 经典硬止盈止损复盘版（魔术号 201） | 桥本地按 H1/M15 EMA20/50 与斜率定方向，方向一致用 M5 ATR 算 SL/TP 直接下市价单；持仓不干预；止损平仓 → DeepSeek 复盘入库；止盈直接解锁。 |
| [**02_Hybrid**](02_Hybrid/README.md) | 快慢双层过滤复盘版（魔术号 202） | 在 01 基础上增加本地前置过滤（点差、ATR 区间、快照新鲜度等）；同样 EMA+ATR 本地生成市价单；止损平仓 → DeepSeek 复盘入库。 |
| [**03_Active**](03_Active/README.md) | AI 全程盯盘接管复盘版（魔术号 203） | EMA+ATR 本地开仓；持仓期间默认每 45 秒由 DeepSeek 复核（KEEP/推保本/收紧止损/提前平仓，只紧不松 SL、最短 180 秒、2 次确认）；止损平仓复盘入库，其它出口直接解锁。 |

> 三个版本各自独立魔术号和信号目录，**同一账户、同一品种不要同时挂载多个版本**，否则会各开各的单。请一次只运行一个版本。

---

## 发布包目录结构（数据库位置也标出来了）

```text
DeepSeek_EA/
├── README.md
├── INSTALL_WINDOWS.md
├── INSTALL_MAC.md
├── DATABASE.md
├── VERSIONS.md
├── RISK_AND_SECURITY.md
├── CHANGELOG.md
├── LICENSE
├── 01_Classic/
│   ├── README.md
│   ├── windows/
│   │   ├── XAUUSD_Single_Classic_EA.ex5
│   │   ├── bridge_classic.exe
│   │   ├── start_bridge.bat
│   │   ├── config/deepseek_config.example.json
│   │   └── data/memory.db            ← 已初始化的空数据库（0 条记录）
│   └── mac/
│       ├── XAUUSD_Single_Classic_EA.ex5
│       ├── bridge_classic
│       ├── start_bridge.command
│       ├── config/deepseek_config.example.json
│       └── data/memory.db            ← 已初始化的空数据库（0 条记录）
├── 02_Hybrid/   （结构相同：bridge_hybrid.exe / bridge_hybrid，data/memory.db）
└── 03_Active/   （结构相同：bridge_active.exe / bridge_active，data/memory.db）
```

**数据库一句话位置**：哪台电脑、哪个平台运行桥，数据库就在那个平台文件夹的 `data/memory.db`（例如 Windows 用 `01_Classic\windows\data\memory.db`，Mac 用 `01_Classic/mac/data/memory.db`）。发布包已附空库，桥启动直接使用；删除后启动桥会自动重建；它不在 MT5 的 `Common\Files` 里（那里只是 EA↔桥通信的 JSON 文件）。详见 [DATABASE.md](DATABASE.md)。

---

## 快速安装（详细步骤看对应安装文档）

### Windows
1. 解压到固定目录（如 `D:\DeepSeek_EA`）。
2. 把对应版本 `windows\XAUUSD_Single_*.ex5` 复制到 MT5 的 `MQL5\Experts`，在导航器右键「刷新」，拖到 XAUUSD 图表。
3. 双击该版本 `windows\start_bridge.bat`，首次会自动打开 `config\deepseek_config.json`，填入自己的 DeepSeek API Key 保存，保持黑色桥窗口开着。
4. 看图表左上角面板应显示「桥在线 / Key 已加载」；先在**模拟账户**把 EA 输入参数 `EnableTrading` 改为 `true` 测试（`AllowRealAccount` 保持 `false` 拒绝实盘）。
5. 数据库在 `windows\data\memory.db`。

### macOS（Apple Silicon arm64）
1. 解压到例如 `~/DeepSeek_EA`。
2. 把对应版本 `mac/XAUUSD_Single_*.ex5` 复制到 Mac 版 MT5 的 `MQL5/Experts`（用 MT5 菜单「文件 → 打开数据文件夹」进入），刷新导航器后拖到 XAUUSD 图表。
3. 双击 `mac/start_bridge.command`（首次可能被 Gatekeeper 拦住：右键 → 打开，或 `xattr -dr com.apple.quarantine .`）；自动生成 `config/deepseek_config.json` 并打开编辑，填入自己的 API Key 保存，重新运行并保持终端窗口开着。
4. 看面板「桥在线 / Key 已加载」；先在模拟账户把 `EnableTrading` 改为 `true`。
5. 数据库在 `mac/data/memory.db`。

---

## 重要规则

- **一单一结**：场上本版本持仓 + 挂单必须为 0 才能开新单；持仓期间绝不加仓；平仓后进入复盘锁，收到复盘回执才解锁下一单；没有任何网格、马丁、补仓代码。
- **硬止损止盈归 EA**：开仓必须同时带服务器端 SL/TP；SL 距离限制在 `[MinSlUSD, MaxSlUSD]`（默认 2.5~8.0 美元），盈亏比不低于 `MinRiskReward`；固定手数，禁止翻倍。
- **开仓逻辑（v1.0.5 起）**：H1/M15 的 EMA20/50 与 EMA20 斜率一致决定方向；方向一致时由桥用 M5 ATR14 计算 SL/TP 并本地直接写单，不调用模型开仓；方向不一致直接 HOLD。
- **复盘与数据库**：只有**止损（SL）**平仓会做确定性微回测 + DeepSeek 复盘并写入 `data/memory.db`；**止盈（TP）**、提前平仓、手动平仓等不调用复盘、不写库，桥直接写 `review_ack.json` 解锁。
- **API Key**：放在桥的 `config/deepseek_config.json`（本机明文，不上传），不需要端口、不需要 MT5 WebRequest 白名单。不要分享该配置文件或截图。
- **通信文件按终端独立（v1.1.0 起）**：三版 EA 不再使用所有终端共享的 `Common\Files`，而是读写各自 MT5 终端实例的本地 `MQL5\Files\ai_v2_<版本>\`；桥启动后会自动发现本机所有 MT5 终端的 `MQL5\Files` 目录并逐个终端独立处理。多个 MT5 终端/账户同时运行同一个版本也不会抢同一个 `snapshot.json`；**同一个 MT5 终端内同一版本仍只挂一张图/一个实例**。Windows 路径通常为 `%APPDATA%\MetaQuotes\Terminal\<终端实例ID>\MQL5\Files\ai_v2_*\`；Mac 便携版为 `~/Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/Program Files/MetaTrader 5/MQL5/Files/ai_v2_*/`。如果 MT5 是便携/自定义数据目录未被自动发现，可在启动桥前设置环境变量 `MT5_TERMINAL_FILES` 指向该终端的 `MQL5\Files` 目录（或使用 `--io-dir`/`--ai-dir`）。
- **模型**：DeepSeek 当前受支持模型 `deepseek-flash` / `deepseek-v4-pro`，写在配置 JSON 里，将来换模型改配置即可。
- **账户币种**：支持 `USD` 与 `USC`（美分账户）；金额参数按美元填写，USC 自动按 1 USD = 100 USC 换算。
- **无源码**：仓库/压缩包只含 `.ex5`、打包好的桥可执行文件、配置模板、空数据库与文档，不含 `.mq5`/`.mqh`/`.py` 源码。
