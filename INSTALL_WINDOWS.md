# Windows 安装指南（三版本通用）

> [!CAUTION]
> 请先在**模拟账户**完成全部验证，再考虑实盘。EA 默认 `EnableTrading=false`（不交易）、`AllowRealAccount=false`（实盘账户拒绝开单）。使用前完整阅读 [RISK_AND_SECURITY.md](RISK_AND_SECURITY.md)。

本指南是三版本通用的 Windows 安装流程总览。每个版本文件夹里都有**自己的完整使用文档**（`01_Classic/README.md`、`02_Hybrid/README.md`、`03_Active/README.md`），内容更详细，遇到问题时以对应版本的 README 为准。

---

## 一、安装前准备

1. Windows 10/11 电脑，已安装 **MetaTrader 5**。
2. 一个**模拟账户**（首次必须）。
3. DeepSeek 开放平台的 **API Key**（建议单独建一个 Key 并设置额度上限）。
4. 从本项目下载对应版本的文件夹（`01_Classic/` 或 `02_Hybrid/` 或 `03_Active/`），放到电脑上任意位置（不要放桌面临时目录以外就都可以）。

每个版本文件夹的 Windows 部分：

```text
01_Classic/
└── windows/
    ├── XAUUSD_Single_Classic_EA.ex5   # 编译好的 EA
    ├── bridge_classic.exe             # Windows 本机 AI 桥（免装 Python）
    ├── start_bridge.bat               # 双击启动桥
    └── config/deepseek_config.example.json
```

---

## 二、安装 EA

1. 打开 MT5 并登录**模拟账户**，打开 `XAUUSD`（黄金）图表。
2. 菜单「**文件 → 打开数据文件夹**」。
3. 进入 `MQL5\Experts`，把 `windows\XAUUSD_Single_*.ex5` **复制**进去（是复制文件到文件夹，不是把内容粘贴到图表）。
4. 回到 MT5，在「导航器 → EA交易/智能交易」上右键「刷新」。
5. 把 EA 拖到 XAUUSD 图表上。

---

## 三、配置 API Key（JSON 文件方式，无需端口/白名单）

1. 双击该版本的 `windows\start_bridge.bat`。首次运行会自动从 `deepseek_config.example.json` 复制出 `deepseek_config.json` 并用记事本打开。
2. 把 `"api_key"` 的值换成你自己的 DeepSeek API Key（`sk-` 开头），保存关闭。
3. 再次双击 `start_bridge.bat`（或直接双击 `bridge_classic.exe`），**保持桥窗口一直开着**。
4. 模型等配置保留默认：01/03 用 `deepseek-v4-pro`（思考开）；02 快层 `deepseek-flash`（思考关）+ 慢层 `deepseek-v4-pro`。以后 DeepSeek 换模型，改 JSON 里的 `model` 字段即可，无需重新下载。

> EA 不访问本机 HTTP 端口，也不需要配置 MT5 WebRequest 白名单——Key 只放在桥的 JSON 配置文件里。

---

## 四、挂图与面板检查

1. EA 参数里保持 `EnableTrading=false`、`AllowRealAccount=false` 先观察。
2. 图表左上角状态面板应显示：桥/Key 状态、最新信号、持仓与浮盈、SL/TP、复盘锁、当日盈亏、连亏数。
3. 面板显示桥不在线或 Key 未加载：检查桥窗口是否在运行、`config\deepseek_config.json` 是否已填真实 Key。

---

## 五、模拟盘验证清单

- [ ] 桥窗口运行正常，无 API 报错。
- [ ] 面板显示「桥在线 / Key 已加载」。
- [ ] `EnableTrading=true` 后能在模拟账户正常开单（仅模拟账户）。
- [ ] 每单带硬止损/止盈；止损单平仓后复盘解锁，止盈直接解锁。
- [ ] 一单未结（含挂单）时不开新单；同账户同品种只挂一个版本。
- [ ] 连亏/日亏熔断触发后 EA 停手。
- [ ] 重启 MT5 和桥后，EA 能正确恢复状态、不重复开单。

---

## 六、常见问题

| 现象 | 排查 |
| :--- | :--- |
| 桥窗口一闪而过 | 命令行运行 `bridge_classic.exe` 看具体报错；确认 `config/deepseek_config.json` 存在且填了真实 Key |
| DeepSeek 返回 401 或额度错误 | 检查 JSON 中 `api_key` 是否正确，并查看 DeepSeek 账户额度 |
| 面板桥不在线 | 桥窗口被关了；重新双击 `start_bridge.bat` 并保持开着 |
| `.ex5` 拖不进图表 / 找不到 EA | 先复制进 `MQL5\Experts` 再在导航器右键「刷新」；不能把文件内容粘贴到图表 |
| EA 不下单 | 确认是模拟账户、`EnableTrading=true`；检查是否在新闻过滤/禁开时段/连亏冷却/点差过滤中（看面板与日志） |
| 日志反复出现 `trade_session_block` | 旧版 EA 在经纪商无时段表时会误判休市；升级到 v1.0.6（01/03 版）后，无时段表时仅在 `SYMBOL_TRADE_MODE_FULL` 且报价有效、新鲜（≤29 秒）时回退放行 |
| SmartScreen 拦截 | 「更多信息 → 仍要运行」；未签名程序的正常提示 |

更多内容见各版本 `README.md` 与 [RISK_AND_SECURITY.md](RISK_AND_SECURITY.md)。
