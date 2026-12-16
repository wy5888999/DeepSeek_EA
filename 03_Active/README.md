# 03 AI 全程盯盘接管复盘版 · 使用文档

> 所属项目：[DeepSeek EA 三版本公开版](../README.md)。使用前请先阅读 [安全与交易风险说明](../RISK_AND_SECURITY.md) 与 [LICENSE](../LICENSE)。

**这是第 03 版：03 AI 全程盯盘接管复盘版。** DeepSeek 负责开单 + 持仓中途定时读指标做管理决策（`KEEP` 继续持有 / `MOVE_BE` 推保本 / `TRAIL_SL` 收紧止损 / `CLOSE_EARLY` 提前平仓）+ 硬 SL 兜底 + 平仓双维复盘。最贴近真人盯盘，也最依赖 AI 盘中判断。

- 文件：`XAUUSD_Single_Active_EA.ex5`
- 本机桥：Windows `bridge_active.exe` / macOS `bridge_active`
- 魔术号：`203`；信号目录：MT5 `Common\Files\ai_v2_active\`（EA 与桥自动使用，无需手动设置）
- 默认模型配置：`deepseek-v4-pro`（`thinking: true`）
- 默认风控状态：`EnableTrading=false`（不交易）、`AllowRealAccount=false`（实盘账户拒绝开单）
- 只紧不松止损：EA 拒绝任何放宽或取消止损的请求。
- 提前平仓防抖：最短持仓 180 秒（`MaxHoldBeforeEarlyCloseSec`），连续 2 次确认才会执行（`EarlyCloseConfirmCount=2`）。

---


> **复盘与数据库规则**：只有**止损（SL）**平仓才会调用 DeepSeek 复盘并写入本版本的 `data/memory.db`；**止盈（TP）**及其它平仓不调用复盘、不写数据库，桥会直接写 `review_ack.json` 解锁下一单。


> **数据库**：本版本发布包已自带初始化好的空库 `data/memory.db`（SQLite，0 条记录，仅表结构）；桥启动后直接使用，只有**止损（SL）**平仓的复盘记录会写入，止盈不写库。删除后桥会自动重建空库。

## 一、这个文件夹里有什么

```text
windows/
  XAUUSD_Single_Active_EA.ex5                 # MT5 编译好的 EA
  bridge_active.exe         # Windows 本机 AI 桥（免 Python、无源码）
  start_bridge.bat     # 双击启动桥（首次自动生成配置并打开记事本）
  config/deepseek_config.example.json
mac/
  XAUUSD_Single_Active_EA.ex5                 # MT5 编译好的 EA（与 Windows 相同）
  bridge_active             # macOS（Apple Silicon arm64）本机 AI 桥
  start_bridge.command # 双击/右键打开启动桥
  config/deepseek_config.example.json
```

> 三个版本共用同一个 XAUUSD 品种，但各有独立魔术号和信号目录。**同一账户同一品种不要同时挂载多个版本**，否则可能同时开出多单。请一次只测试并运行一个版本。

---

## 二、Windows 安装与运行

### 1. 安装 EA

1. 打开 MT5 并登录**模拟账户**，打开 `XAUUSD` 图表。
2. 在 MT5 菜单选择「**文件 → 打开数据文件夹**」。
3. 进入 `MQL5\Experts` 目录，把 `windows\XAUUSD_Single_Active_EA.ex5` 复制进去（这是把文件复制到文件夹，**不是**把内容粘贴到图表或 MetaEditor）。
4. 回到 MT5，在「导航器 → EA交易/智能交易」上右键选择「刷新」，即可看到 `XAUUSD_Single_Active_EA.ex5`。
5. 把它拖到 XAUUSD 图表上。

### 2. 配置 DeepSeek API Key

1. 先双击 `windows\start_bridge.bat`。首次运行时如果 `config\deepseek_config.json` 不存在，脚本会自动从 `config\deepseek_config.example.json` 复制一份并用记事本打开。
2. 把 `"api_key"` 的值改成你自己的 DeepSeek API Key（通常以 `sk-` 开头），保存并关闭记事本。
3. 之后回到启动桥的黑色窗口；如果没有自动启动，可再次双击 `start_bridge.bat` 或直接双击 `windows\bridge_active.exe`。
4. **保持这个桥窗口一直打开**，不要关闭。命令行手动启动方式（排查问题时用）：

```bat
cd /d windows所在文件夹
windows\bridge_active.exe
```

> 模型等其它配置项保留示例默认值即可；如果未来 DeepSeek 更新模型名，可自行修改 `config/deepseek_config.json` 中的 `model` 字段，无需重新下载程序。

### 3. 挂图与面板检查

1. EA 拖到图表后，在「输入参数」里确认：`EnableTrading=false`（默认，先观察）、`AllowRealAccount=false`。
2. 看图表左上角状态面板（`Comment` 文字），应显示：
   - 桥 / Key 状态：桥在线、Key 已加载；
   - 最新信号、持仓与浮盈、SL/TP、复盘锁、今日盈亏、连亏数。
3. 如果面板显示桥不在线或 Key 未加载，先检查桥窗口是否还在运行、`windows\config\deepseek_config.json` 是否填了 API Key。

### 4. 在模拟账户开启交易测试

确认模拟账户、面板正常后，把 EA 参数 `EnableTrading` 改为 `true`，再开始观察开单与平仓复盘。`AllowRealAccount=false` 会在实盘账户上拒绝开单；**不要**在没完成充分测试前改成 `true`。

### 5. 文件位置

EA 与桥通过 MT5 的共享目录通信（一般自动识别，无需设置）：

```text
%APPDATA%\MetaQuotes\Terminal\Common\Files\ai_v2_active\
```

其中会有 `snapshot.json`、`decision.json`、`closed_trade.json`、`review_ack.json`、`bridge_status.json` 等文件。若你的 MT5 数据目录不在此处，可在启动桥前设置环境变量 `MT5_COMMON_FILES` 指向实际的 `Common\Files` 目录。

---

## 三、macOS 安装与运行

> 当前 `mac/` 下的 `bridge_active` 是 **Apple Silicon（arm64）** 可执行文件，适用于 Apple Silicon Mac；打包时未签名，首次打开可能被 Gatekeeper 拦截。

### 1. 安装 EA

1. 打开 Mac 版 MT5 并登录**模拟账户**，打开 `XAUUSD` 图表。
2. 在 MT5 菜单选择「**文件 → 打开数据文件夹**」，进入 `MQL5/Experts`（Mac 版 MT5 一般位于 `~/Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/Program Files/MetaTrader 5/MQL5/Experts`，用菜单打开最稳妥）。
3. 把 `mac/XAUUSD_Single_Active_EA.ex5` 复制进去，然后在 MT5「导航器」右键「刷新」，再拖到 XAUUSD 图表。

### 2. 配置 API Key

1. 用文本编辑器打开 `mac/config/deepseek_config.json`（若不存在，把 `mac/config/deepseek_config.example.json` 复制并改名为 `deepseek_config.json`）。
2. 把 `"api_key"` 的值改成你自己的 DeepSeek API Key，保存。
3. 也可以直接双击 `mac/start_bridge.command`，首次会自动生成配置并用文本编辑打开，填好保存后再运行一次。

### 3. 启动本机 AI 桥

- 在 Finder 里进入 `mac` 文件夹，双击 `start_bridge.command`；或在终端执行：

```bash
cd mac所在文件夹
chmod +x bridge_active start_bridge.command
./bridge_active
```

- 如果提示「无法打开，因为来自身份不明的开发者」：在 Finder 中**右键点击文件 → 打开 → 仍要打开**，或在终端执行：

```bash
xattr -dr com.apple.quarantine .
```

- 保持终端/桥窗口运行，不要关闭。桥会自动查找 Mac 版 MT5 的共享目录：

```text
~/Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/users/user/AppData/Roaming/MetaQuotes/Terminal/Common/Files/ai_v2_active/
```

如果你的 MT5 共享目录位置不同，可在启动前设置 `MT5_COMMON_FILES` 环境变量，或在终端用 `--io-dir`/`--ai-dir` 指定目录（其他参数见 `--help`）。

### 4. 挂图与开启测试

同 Windows：先在输入参数保持 `EnableTrading=false`、`AllowRealAccount=false` 观察面板（桥在线、Key 已加载、信号/持仓/复盘锁等），确认模拟账户后再把 `EnableTrading` 改为 `true`。

---

## 四、账户币种支持

本版本支持 **USD** 与 **USC（美分账户）**：所有金额类参数（`MaxDailyLossUSD`、`MaxSlUSD` 等）仍按**美元**填写，桥与 EA 会在 USC 账户上自动按 **1 USD = 100 USC** 换算（例如 50 美元本金 = 5000 USC）。其它币种账户会被 EA 拒绝交易。

---

## 五、常见问题

| 现象 | 排查 |
| :--- | :--- |
| 双击桥窗口一闪而过 / 提示配置文件错误 | 确认 `config/deepseek_config.json` 存在且已把 `api_key` 换成自己的真实 Key（不是 `YOUR_DEEPSEEK_API_KEY` 或空字符串）；在终端/命令行运行可看到具体提示 |
| 面板显示桥不在线或 Key 未加载 | 确认桥程序正在运行且窗口没关；确认配置文件名是 `deepseek_config.json`（不是 `.example.json`）；确认 EA 与桥版本对应同一个文件夹 |
| 无法把 `.ex5` 拖进图表 / 找不到 EA | 必须先把 `.ex5` 文件复制进 MT5 的 `MQL5/Experts` 目录，再在导航器右键刷新；不能把文件内容粘贴到图表 |
| MT5 提示不允许交易 / EA 不下单 | 先确认是模拟账户；EA 默认 `EnableTrading=false`，在参数里改为 `true`；实盘账户默认会被 `AllowRealAccount=false` 拒绝 |
| Windows 提示未知发布者 / SmartScreen | 点击「更多信息 → 仍要运行」；这是未签名程序的正常提示 |
| macOS 提示无法打开 | 右键 → 打开；或终端执行 `xattr -dr com.apple.quarantine .` |
| 一直不产生信号 | 检查桥窗口是否报 API 错误、Key 是否有效/有余额、当前是否在新闻过滤/禁开时段/连亏冷却，以及面板上的状态 |

更多风险与 API Key 保管事项见 [../RISK_AND_SECURITY.md](../RISK_AND_SECURITY.md)。

---

## 六、免责声明

本软件按「现状」提供，不构成投资建议，不保证盈利；交易可能导致本金损失。请在模拟账户充分测试并自行承担全部使用风险。完整条款见 [../LICENSE](../LICENSE)。
