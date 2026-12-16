# DeepSeek EA · XAUUSD 一单一结 + DeepSeek 闭环复盘（公开二进制发行版）

面向 **MetaTrader 5 (MT5)** 的 XAUUSD（黄金）自动化交易 EA，包含三个独立的版本。每套版本都严格遵循「**一单一结 + 硬止损/硬止盈 + 平仓后 DeepSeek 复盘 + SQLite 记忆库**」，并随附打包好的 Windows 与 macOS 本机 AI 桥程序（**无需安装 Python，也不含任何源码**）。

> [!CAUTION]
> **本软件涉及真实资金交易，不构成投资建议，不保证盈利。** 当前版本尚未完成模拟盘端到端验证，请务必先在**模拟账户**充分测试。三个版本的 EA 默认 `EnableTrading=false`（不交易），且默认 `AllowRealAccount=false`（拒绝实盘账户交易）。使用前请完整阅读 [RISK_AND_SECURITY.md](RISK_AND_SECURITY.md) 与 [LICENSE](LICENSE)。

---

## 三个版本（每套独立文件夹 + 各自的使用文档）

| 文件夹 | 版本 | 核心机制 |
| :--- | :--- | :--- |
| [**01_Classic**](01_Classic/README.md) | 经典硬止盈止损复盘版（方案 A） | DeepSeek 读指标定方向与 SL/TP → 单笔挂硬 SL/TP 走完 → 止损平仓后复盘入库（止盈直接解锁不入库）。归因最干净，推荐先试这一版。 |
| [**02_Hybrid**](02_Hybrid/README.md) | 快慢双层过滤复盘版（方案 A+C） | 快层 `deepseek-flash` 初筛过滤噪音 → 共振才用 `deepseek-v4-pro` 深度决策与复盘；支持限价回踩单。 |
| [**03_Active**](03_Active/README.md) | AI 全程盯盘接管复盘版（方案 B） | 开单 + 持仓中途定时管理（继续持有 / 推保本 / 收紧止损 / 提前平仓）+ 硬 SL 兜底 + 平仓双维复盘。 |

每个版本文件夹结构一致：

```text
01_Classic/
├── README.md                    # 该版本自己的完整使用文档（Windows + macOS）
├── windows/
│   ├── XAUUSD_Single_Classic_EA.ex5   # 编译好的 EA（复制到 MT5 的 MQL5\Experts）
│   ├── bridge_classic.exe             # Windows 本机 AI 桥（免源码、免装 Python）
│   ├── start_bridge.bat               # 双击启动桥（首次自动生成配置并打开记事本）
│   └── config/deepseek_config.example.json
└── mac/
    ├── XAUUSD_Single_Classic_EA.ex5   # 同一份编译好的 EA
    ├── bridge_classic                 # macOS（Apple Silicon arm64）本机 AI 桥
    ├── start_bridge.command           # 双击/右键打开启动桥
    └── config/deepseek_config.example.json
```

`02_Hybrid` 与 `03_Active` 同理，只是文件名与配置里的模型不同。

其他仓库文件：
- [RISK_AND_SECURITY.md](RISK_AND_SECURITY.md) — API Key 与实盘风险说明（**必读**）
- [**VERSIONS.md**](VERSIONS.md) — **三个版本的区别与选型对比（必看）**
- [CHANGELOG.md](CHANGELOG.md) — 版本变更
- [LICENSE](LICENSE) — 无源码二进制发行许可

---

## 快速开始（三步）

1. **准备 DeepSeek API Key**：前往 DeepSeek 开放平台创建你自己的 API Key。建议单独建一个 Key 并设置额度上限。
2. **选择版本，按其 README 安装**：把 `.ex5` 放进 MT5 的 `MQL5\Experts`，在 `config/deepseek_config.json` 里填入自己的 API Key，启动桥程序，再把 EA 拖到 **XAUUSD** 图表。
3. **先模拟盘，后考虑实盘**：先在模拟账户把 EA 参数 `EnableTrading` 改为 `true` 验证；`AllowRealAccount` 保持 `false` 即拒绝实盘下单。只有你完全理解风险后才可自行改为 `true`，后果自负。

---

## 重要说明

- **API Key 存放**：Key 只保存在本机 `config/deepseek_config.json`（明文），不经过任何第三方服务器，也不会上传到本仓库。不要把这个文件、截图或含 Key 的日志发给别人。
- **无需端口 / WebRequest**：EA 与本机桥通过 MT5 的 `Common\Files\ai_v2_*` 目录 JSON 文件通信，不需要设置 MT5 WebRequest 白名单，也没有本机端口。
- **模型**：当前使用 DeepSeek 官方受支持模型 `deepseek-flash` 与 `deepseek-v4-pro`；模型名写在配置 JSON 里，未来官方更新模型时可直接修改配置，不必重新下载程序。
- **账户币种**：支持 `USD` 与 `USC`（美分账户）；风控金额参数按美元填写，程序在 USC 账户自动按 1 USD = 100 USC 换算。
- **同一账户同一品种不要同时挂载多个版本**：三个版本各自只检查自己魔术号（201/202/203）的持仓，同时挂可能同时开出多单。
- **先桥后 EA**：先启动桥程序并保持窗口打开，再在 MT5 挂 EA；顺序反了面板会显示桥不在线。
- **没有源码**：本仓库只放编译后的 `.ex5`、打包好的桥可执行文件、配置模板与文档，不含 `.mq5`/`.mqh`/`.py` 源码。
- **复盘与数据库规则**：只有**止损（SL）**平仓会进入 DeepSeek 复盘并写入该版本的 `data/memory.db`（`trades`/`lessons`）；**止盈（TP）**及其它平仓跳过复盘、不写数据库，桥直接写回 `review_ack.json` 解锁下一单。
- **数据库**：发布包每个平台文件夹已自带初始化好的空库 `data/memory.db`（仅表结构、0 条记录、无个人数据）；桥启动后直接使用，删除后也会自动重建。
