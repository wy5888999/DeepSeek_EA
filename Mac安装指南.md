# macOS 安装与运行指南（三版本通用）

> [!CAUTION]
> 请先在**模拟账户**验证后再考虑实盘。EA 默认 `EnableTrading=false`、`AllowRealAccount=false`。使用前请阅读 [风险与安全.md](风险与安全.md)、[数据库说明.md](数据库说明.md) 与 [LICENSE](LICENSE)。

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
└── data/memory.db                   已初始化空数据库（0 条记录）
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
6. 不需要端口或 MT5 WebRequest 白名单；桥只读本地 `config/deepseek_config.json`。

配置示例（真实 Key 只填在你本机 `deepseek_config.json`，不要放回 `.example` 或发给别人）：
```json
{
  "api_key": "sk-你的DeepSeek密钥",
  "base_url": "https://api.deepseek.com/chat/completions",
  "model": "deepseek-flash",
  "thinking": true
}
```

三版默认模型均为 `deepseek-flash`（4.1 Flash）；02_Hybrid 的 `fast_model` 与 `deep_model` 默认也都是 `deepseek-flash`。如需继续使用 `deepseek-v4-pro`，把 `model`（02_Hybrid 为 `deep_model`）改回 `deepseek-v4-pro` 即可，改配置即生效，无需重新编译桥程序。

---

## 四、挂图与面板检查

1. 图表左上角状态面板应显示：桥状态、Key 是否加载、最新信号、持仓与浮盈、SL/TP、复盘锁、今日盈亏、连亏数。
2. EA 输入参数均为中文：默认 `允许自动交易（总开关，默认关闭）`=false、`允许实盘账户开单（false=拒绝实盘）`=false。
3. 确认模拟账户后，把「允许自动交易」改为 true 测试；`AllowRealAccount` 保持 false。

---

## 五、数据库在哪

- **位置**：`{版本文件夹}/mac/data/memory.db`（与 `bridge_*` 同级的 `data` 文件夹）。
- 每版独立；发布包已附带初始化好的空库（0 条记录、无个人数据）；桥启动直接使用；删除后启动桥会自动重建。
- 只有**止损（SL）**平仓复盘会写入；止盈及其它平仓不写库。
- 查看方式：
  ```bash
  cd ~/DeepSeek_EA/01_Classic/mac
  sqlite3 data/memory.db ".tables"
  sqlite3 data/memory.db "select * from trades;"
  ```
  也可用 DB Browser for SQLite 打开。
- 它与 EA↔桥通信目录不同：桥与 EA 交换的 `snapshot.json`、`decision.json`、`closed_trade.json`、`review_ack.json`、`bridge_status.json` 现在放在**每个 MT5 终端自己的本地 `MQL5/Files/ai_v2_*`**（本机便携版通常 `~/Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/Program Files/MetaTrader 5/MQL5/Files/ai_v2_*/`；标准 Wine 终端在 `~/Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/users/user/AppData/Roaming/MetaQuotes/Terminal/<终端实例ID>/MQL5/Files/ai_v2_*/`），不再使用共享 `Common/Files`。桥会自动发现所有终端目录并逐个处理；如果你的 MT5 路径特殊，可设置环境变量 `MT5_TERMINAL_FILES` 指向实际的 `MQL5/Files` 目录，或用 `--io-dir`/`--ai-dir` 参数。详见 [数据库说明.md](数据库说明.md) 与 [数据库连接与检查.md](数据库连接与检查.md)（数据库连接与检查方法）。

---

## 六、模拟盘验证清单

- [ ] 桥终端运行正常、无 API 报错。
- [ ] 面板显示「桥在线 / Key 已加载」。
- [ ] 模拟账户把「允许自动交易」改为 true 后能正常开单。
- [ ] 每单带硬 SL/TP；SL 平仓后复盘解锁，TP 平仓直接解锁。
- [ ] 有持仓/挂单时不重复开单；同账户同品种只挂一个版本。
- [ ] 日亏/连亏熔断生效；重启后能恢复状态。
- [ ] `mac/data/memory.db` 中只在止损平仓后出现新记录。

---

## 七、常见问题

| 现象 | 排查 |
| :--- | :--- |
| 双击提示未验证开发者 | 右键 → 打开 → 仍要打开；或 `xattr -dr com.apple.quarantine .` |
| 桥窗口报配置文件错误 | 确认 `mac/config/deepseek_config.json` 存在且 `api_key` 已填真实 Key |
| 提示无法执行 / Permission denied | 终端执行 `chmod +x bridge_* start_bridge.command` |
| 面板显示桥不在线 | 桥终端窗口是否还开着；确认配置文件名是 `deepseek_config.json` |
| EA 不下单 | 模拟账户、`EnableTrading=true`；检查新闻/禁开时段/连亏冷却/点差/EMA 方向不一致 HOLD |
| 找不到数据库 | 在 `mac/data/memory.db`，不在 MT5 通信目录（本地 MQL5/Files 只放 JSON 通信文件）；删除后启动桥会自动重建空库 |

更多见各版本 `使用说明.md`、[数据库说明.md](数据库说明.md)、[风险与安全.md](风险与安全.md)。
