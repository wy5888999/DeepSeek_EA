# 数据库连接与检查指南（怎么打开 / 连接 / 验证成功）

> 对应数据库说明：[DATABASE.md](DATABASE.md)  
> 适用版本：三版 EA（01_Classic / 02_Hybrid / 03_Active），Windows 与 macOS 通用。

---

## 一、先弄清楚：这里的“连接数据库”是什么

本项目的数据库是**本地 SQLite 文件**（每个版本、每个平台各一个 `data/memory.db`），不是 MySQL / PostgreSQL / SQL Server 这样的数据库服务器，因此：

- **没有** 主机地址、端口、用户名、密码、连接 URL、连接字符串；
- **不需要** 建库、建表、导入 SQL、配置 ODBC；
- 所谓“连接数据库”，就是**用支持 SQLite 的工具打开本机的 `data/memory.db` 文件**；
- 桥程序启动后会自己创建并使用该文件（v1.2.0 发布包内已附带初始化好的空库模板），你不需要手动把数据库“导入链接”到程序里；
- 如果你在某个系统/网页里想找一个“数据库导入链接/连接地址”，那是找不到的：它只能作为本地 `.db` 文件被 SQLite 工具打开，或把文件复制/导出给别人。

**数据库什么时候有内容**：只有**止损（SL）平仓**后，等 3 根 M5 收盘（约 15 分钟）+ DeepSeek 复盘完成，桥才会把记录写入 `data/memory.db`。止盈（TP）、AI 提前平仓、手动平仓不会写库。

---

## 二、数据库文件在哪里

数据库在**实际运行桥的那个平台文件夹**下：

| 版本 | Windows（解压目录下） | macOS（解压目录下） |
| :--- | :--- | :--- |
| 01 经典版 | `01_Classic\windows\data\memory.db` | `01_Classic/mac/data/memory.db` |
| 02 快慢版 | `02_Hybrid\windows\data\memory.db` | `02_Hybrid/mac/data/memory.db` |
| 03 盯盘版 | `03_Active\windows\data\memory.db` | `03_Active/mac/data/memory.db` |

- 发布包已附带对应版本的**空库模板**（0 条记录，无个人数据），首次打开就能看到表结构。
- 如果删除 `data/memory.db`，桥下次启动会自动重建空库。
- 03 版可在 `config/deepseek_config.json` 的 `memory_db` 字段查看/指定数据库路径；01/02 版默认使用桥程序目录下的 `data/memory.db`（命令行可用 `--db` 指定）。
- 数据库**不在** MT5 的 `MQL5/Files` 或 `Common/Files` 通信目录里；那里只放 EA 与桥交换的 JSON 文件。

---

## 三、连接方式 A：DB Browser for SQLite（推荐，Windows / macOS 图形界面）

### 1. 安装与打开
1. 下载安装 **DB Browser for SQLite**（官网 `https://sqlitebrowser.org/`，免费）。
2. 打开软件 → 点左上角 **「打开数据库」/「Open Database」**。
3. 选择对应版本的 `data/memory.db`：
   - Windows 例：`D:\DeepSeek_EA\01_Classic\windows\data\memory.db`
   - macOS 例：`~/DeepSeek_EA/01_Classic/mac/data/memory.db`
4. 如果询问是否创建/打开，选择打开现有文件即可（**不需要**新建数据库）。

### 2. 怎么确认“连接成功”
打开后检查以下任意/全部项都出现即成功：
- **「数据库结构」页**能看到表：`trades`、`lessons`、`rules_summary`；03 版还会多一个 `manage_actions`；
- 点 **「浏览数据」**，选择 `trades` 表，能看到列（`position_id`、`side`、`exit_reason`、`net_pnl_usd` 等）；新库为 0 行；
- 点 **「执行 SQL」** 运行：
  ```sql
  PRAGMA integrity_check;
  ```
  返回 `ok` 即数据库文件正常；
  ```sql
  SELECT COUNT(*) FROM trades;
  SELECT COUNT(*) FROM lessons;
  ```
  能正常返回数字（新库返回 0）即读写正常。
- 如果桥之后产生了止损复盘记录：在 DB Browser 中按 **F5 / 刷新**即可看到 `trades` 多出新行。

> 建议：查看时不要在 DB Browser 里修改/删除表或停留在“写入事务”中；查看完可关闭或保持只读浏览，避免长时间锁库。

---

## 四、连接方式 B：命令行 `sqlite3`

### macOS
系统通常自带 `/usr/bin/sqlite3`，打开终端执行：
```bash
cd ~/DeepSeek_EA/01_Classic/mac
sqlite3 data/memory.db
```
进入 `sqlite>` 提示符后：
```sql
.tables
PRAGMA integrity_check;
SELECT COUNT(*) FROM trades;
SELECT position_id, side, exit_reason, net_pnl_usd, closed_at
FROM trades ORDER BY closed_at DESC LIMIT 10;
.quit
```
也可以一条命令直接查（不进入交互）：
```bash
sqlite3 data/memory.db ".tables"
sqlite3 data/memory.db "PRAGMA integrity_check;"
sqlite3 data/memory.db "SELECT COUNT(*) FROM trades;"
```

### Windows
如果系统没有 `sqlite3` 命令，可安装 SQLite 官方命令行工具（或用 Python 内置 sqlite3，见方式 C）。安装后在“命令提示符 / PowerShell”中执行：
```bat
cd /d D:\DeepSeek_EA\01_Classic\windows
sqlite3 data\memory.db ".tables"
sqlite3 data\memory.db "PRAGMA integrity_check;"
sqlite3 data\memory.db "SELECT COUNT(*) FROM trades;"
```
看到 `trades lessons rules_summary` 和 `ok`、数字 0 即连接/读取成功。

---

## 五、连接方式 C：Python 内置 `sqlite3`（本机有 Python 时）

不需要安装任何数据库驱动，Python 自带 SQLite 支持。新建 `check_db.py` 或直接运行：

```python
import sqlite3

path = r"D:\DeepSeek_EA\01_Classic\windows\data\memory.db"  # 改成你的实际路径
con = sqlite3.connect(path)
try:
    print("integrity:", con.execute("PRAGMA integrity_check;").fetchone()[0])
    tables = [r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    )]
    print("tables:", tables)
    for table in ("trades", "lessons", "rules_summary"):
        if table in tables:
            print(table, "rows:", con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
finally:
    con.close()
```

期望输出类似：
```text
integrity: ok
tables: ['lessons', 'rules_summary', 'sqlite_sequence', 'trades']
trades rows: 0
lessons rows: 0
rules_summary rows: 0
```
只要不报 `unable to open database file` / `file is not a database`，并且 `integrity: ok`，就说明连接成功。

> 只想只读查看、不误改，可用只读 URI：
> `sqlite3.connect("file:" + path + "?mode=ro", uri=True)`（Windows 路径注意转成 `/` 或正确转义）。桥运行时仍使用正常可写模式。

---

## 六、连接方式 D：DBeaver / Navicat / VS Code SQLite 插件等

- 新建连接时选择 **SQLite / SQLite Database** 类型；
- **不要**选 MySQL/PostgreSQL/SQL Server 填主机端口——它不是数据库服务器；
- 连接参数只需要选择 `.db` 文件路径（Database file），没有用户名/密码/URL；
- 打开后能看到 `trades`、`lessons`、`rules_summary`（03 另有 `manage_actions`）即连接成功；
- VS Code 可安装 SQLite Viewer / SQLite 插件，右键 `memory.db` 打开同样只需选择本地文件。

---

## 七、怎么检查数据库“连接/写入”都成功（检查清单）

1. **文件存在**：对应版本平台目录的 `data/memory.db` 存在且大小约 28 KB（01/02）或 32 KB（03），至少不是 0 字节。
2. **能打开且完整**：DB Browser 打开无报错；`PRAGMA integrity_check;` 返回 `ok`。
3. **表结构正确**：能看到 `trades`、`lessons`、`rules_summary`（03 还有 `manage_actions`）。
4. **查询正常**：`SELECT COUNT(*) FROM trades;` 返回数字；新包为 0。
5. **有交易后能写入**：平一笔**止损** → 等约 15 分钟（3 根 M5 收盘）且 DeepSeek 复盘成功 → 刷新后 `trades` 多 1 行、`lessons` 通常也多 1 条；桥日志/面板复盘锁解除。
6. **确认写的是同一个库**：检查桥的 `config/deepseek_config.json`（03 的 `memory_db`，01/02 的 `--db`）没有把路径改到别处；默认就是桥同目录 `data/memory.db`。
7. **自定义路径**：如果用了自定义绝对路径（如另一块盘），确认该路径存在、有写权限，并用上面的方法打开那个文件检查；不要把数据库放在 OneDrive 等同步盘或只读目录。

---

## 八、常见问题与排查

| 现象 | 原因 / 处理 |
| :--- | :--- |
| 找不到 `data/memory.db` | 先启动一次对应版本的桥，桥会自动创建；确认你看的是桥实际运行的那个平台文件夹（Windows 的 `windows/` 或 Mac 的 `mac/`）；v1.2.0 包内已自带空库 |
| 打开后没有任何数据（0 行） | 正常：发布包是空库模板；只有止损平仓复盘后才有记录；止盈/手动平仓不写库 |
| 平了止损但库里没有记录 | 复盘要等 3 根 M5 收盘（约 15 分钟），且 DeepSeek API Key 有效、桥在运行；看桥窗口/日志是否在重试；只有 `exit_reason=SL` 才写库 |
| 报错 `file is not a database` / 文件损坏 | 数据库文件损坏或被其它内容覆盖；先备份，关闭桥后删除 `data/memory.db`，重启桥会自动重建空库（历史记录会丢失） |
| 报错 `database is locked`（数据库被锁定） | 不要同时运行两个同版本的桥；外部工具不要长时间打开写事务/改数据；关闭多余工具或稍等重试；不要设成只读权限让桥无法写 |
| 报错 `unable to open database file` | 路径不存在/没有写权限/目录被同步盘占用；把整个版本文件夹放到本地可写目录，检查路径拼写；03 检查配置 `memory_db` |
| 外部工具里看不到刚写的新记录 | SQLite 工具需要刷新/重新查询（DB Browser 按 F5）；确认打开的是桥正在写的那个 `memory.db` |
| 想“用链接导入”到网页/BI/表格 | SQLite 是本地文件，没有可粘贴的连接 URL/端口；需要支持上传 SQLite 文件的工具，或先导出 CSV 再导入；不要把数据库文件放到不可信位置 |
| 想备份 | 关闭桥后复制整个 `data/memory.db`；恢复时替换回去再启动桥；不要把含真实交易记录的库发给别人 |

更多表结构、备份与清空说明见 [DATABASE.md](DATABASE.md)。
