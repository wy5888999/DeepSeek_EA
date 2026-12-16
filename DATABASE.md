# 数据库说明（位置、表结构、写入规则、查看方式）

> 想知道**怎么打开/连接数据库、怎么检查连接成功**？请看 [DATABASE_CONNECT.md](DATABASE_CONNECT.md)（含 DB Browser、sqlite3、Python 与常见报错排查）。

三个版本各自使用一个独立的 **SQLite** 本地数据库文件，用来保存**止损平仓后的复盘记录和教训**，供后续开单/复盘查阅。发布包已经为每个版本、每个平台都附带了**初始化好的空数据库（0 条记录，无个人数据）**。

---

## 一、数据库在哪？

原则：**哪个平台运行桥，数据库就在那个平台文件夹的 `data/memory.db`**（与桥可执行文件同级目录）。

| 版本 | Windows 路径（解压后） | macOS 路径（解压后） |
| :--- | :--- | :--- |
| 01 经典版 | `01_Classic\windows\data\memory.db` | `01_Classic/mac/data/memory.db` |
| 02 快慢版 | `02_Hybrid\windows\data\memory.db` | `02_Hybrid/mac/data/memory.db` |
| 03 盯盘版 | `03_Active\windows\data\memory.db` | `03_Active/mac/data/memory.db` |

- 在本地运行包（例如 `/Users/a51/DeepSeek_EA_运行包_50USD`）里同样是：`<版本>/mac/data/memory.db` 或 `<版本>/windows/data/memory.db`。
- 桥程序启动后会把数据库路径解析为**桥程序所在目录下的 `data/memory.db`**（03 版也可在 `config/deepseek_config.json` 的 `memory_db` 字段看到 `data/memory.db`）。
- **不在 MT5 的通信目录里**：EA 与桥交换的 JSON 文件（`snapshot.json`、`decision.json`、`closed_trade.json`、`review_ack.json`、`bridge_status.json`）现在放在**每个 MT5 终端自己的本地 `MQL5\Files\ai_v2_*\`**（Windows 通常 `%APPDATA%\MetaQuotes\Terminal\<终端实例ID>\MQL5\Files\ai_v2_*\`；Mac 便携版 `~/Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/Program Files/MetaTrader 5/MQL5/Files/ai_v2_*/`），不再使用共享 `Common\Files`。数据库是桥自己的文件，别找错地方。
- 如果删除了 `data/memory.db`，下次启动桥会自动重新创建一个空库（表结构自动建立）。

---

## 二、数据库什么时候写入？

- **只有止损（`exit_reason = SL`）平仓**后，EA 锁定复盘、写 `closed_trade.json`，桥做确定性微回测诊断并调用 DeepSeek 复盘，结果写入 `data/memory.db`，然后写 `review_ack.json` 解锁下一单。
- **止盈（TP）**、提前平仓（03 的 `AI_EARLY_CLOSE`）、手动平仓等其它出口：**不调用 DeepSeek 复盘、不写入数据库**，桥直接写回 `review_ack.json` 解锁下一单。
- 桥启动/运行本身会创建或打开数据库文件，但**不会凭空生成交易记录**；空库保持 0 条记录直到第一笔止损平仓复盘完成。

---

## 三、里面有哪些表？

| 表名 | 01/02/03 | 作用 |
| :--- | :--- | :--- |
| `trades` | 全版本 | 每笔止损平仓的全生命周期记录：position_id、方向、手数、开平仓价、SL/TP、持仓时长、MFE/MAE、净盈亏、入场/出场指标快照、平仓原因、微回测诊断、DeepSeek 复盘结论等 |
| `lessons` | 全版本 | DeepSeek 从复盘中提炼的结构化教训卡片（带触发条件、盘面标签、有效期、置信度、启用状态） |
| `rules_summary` | 全版本 | 周期性归并的规则总结（供后续决策注入） |
| `manage_actions` | 仅 03 | 03 版持仓中途的 AI 管理动作记录（推保本 / 收紧止损 / 提前平仓等） |

发布包自带空库初始大小约：01/02 版 28 KB，03 版 32 KB（仅表结构，0 条数据）。

---

## 四、如何查看数据库？

### 图形界面（Windows / macOS）
用 **DB Browser for SQLite**（免费）打开对应的 `data/memory.db`，点「浏览数据」即可看 `trades` / `lessons` / `rules_summary` 等表。

### 命令行 `sqlite3`
Windows：
```bat
cd /d D:\DeepSeek_EA\01_Classic\windows
sqlite3 data\memory.db ".tables"
sqlite3 data\memory.db "select * from trades;"
sqlite3 data\memory.db "select * from lessons;"
```
macOS：
```bash
cd ~/DeepSeek_EA/01_Classic/mac
sqlite3 data/memory.db ".tables"
sqlite3 data/memory.db "select * from trades;"
sqlite3 data/memory.db "select * from lessons;"
```
如果系统没装 `sqlite3`，可以用 DB Browser 或任意 SQLite 查看工具打开。

---

## 五、备份 / 清空 / 迁移

- **备份**：关闭桥程序后，复制整个 `data/memory.db` 文件即可。
- **清空重新开始**：关闭桥程序，删除 `data/memory.db`（或把整个 `data` 文件夹改名备份），下次启动桥会自动创建空库。注意：删除数据库会丢失历史复盘记忆。
- **迁移到另一台电脑**：把对应平台文件夹（`windows` 或 `mac`）完整复制过去即可；`config/deepseek_config.json` 需要重新填自己的 API Key；`data/memory.db` 是纯本地文件。
- **隐私提醒**：发布包里附带的是**空库（0 条记录）**，可以安全分享；一旦你自己跑过止损复盘，`data/memory.db` 就包含你的交易记录，**不要把这个已有记录的文件发给别人**（详见 [RISK_AND_SECURITY.md](RISK_AND_SECURITY.md)）。
