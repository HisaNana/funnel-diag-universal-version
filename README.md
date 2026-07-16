# funnel-diag

`funnel-diag` 是一个平台无关的 Python Agent Skill，用来做通用流量漏斗监控、转化诊断、归因分析和 Markdown 报告生成。

它只负责分析和产出报告，不负责定时调度，也不负责把报告发送到群聊、IM、邮件或任何外部系统。外部机器人、调度器、人工脚本都可以调用它，并自行决定如何投递报告。

## 能实现什么

`funnel-diag` 适合用在这类场景：

- 一个业务流程可以拆成多个顺序步骤，例如访问、点击、提交、支付、注册、留资、内容分发等。
- 每个步骤的数据都能通过 MySQL 或 PostgreSQL 的只读 SQL 查询得到。
- 需要定期比较当前周期和上一周期，判断漏斗是否下滑。
- 需要区分问题是顶部流量整体变少，还是某个步骤的转化效率变差。
- 需要按照日、周、月、季度输出不同深度的报告。
- 需要把配置、历史快照和报告沉淀下来，方便外部系统在沙箱或临时运行环境中做状态恢复。

当前实现支持：

- 自定义漏斗步骤和 SQL 查询。
- MySQL / PostgreSQL 数据源描述。
- 运行时环境变量注入数据库用户名和密码。
- SQL 只读校验，只允许 `SELECT` 或 `WITH ... SELECT`。
- 每个步骤必须返回一个数值型 `value` 字段。
- 日报、周报、月报、季报四种报告层级。
- 顶部流量型下滑和步骤效率型下滑的基础诊断。
- 可配置归因维度和阈值规则。
- 本地 JSON/JSONL 状态存储。
- synthetic snapshots 离线演示和测试模式。
- CLI 输出 Markdown 报告，并保存报告文件。

## 它不做什么

为了保持通用性，这个项目刻意不做以下事情：

- 不绑定任何聊天平台、机器人平台或公司内部系统。
- 不管理定时任务。调度应该由 cron、CI、工作流平台、机器人宿主或其他外部系统负责。
- 不发送消息。CLI 只把 Markdown 报告打印到 stdout，并保存到本地状态目录。
- 不保存数据库密码、token、连接串等明文密钥。
- 不替代数据库只读账号权限。代码里的 SQL 检查只是防护层，生产环境仍然应该使用只读数据库账号。

## 目录结构

```text
.
├── configs/
│   └── example-funnel.yaml          # 示例漏斗配置
├── skill/
│   ├── SKILL.md                     # Agent Skill 使用说明
│   └── references/
│       ├── config-schema.md         # 配置字段说明
│       ├── scheduler-integration.md # 外部调度集成建议
│       └── security.md              # 凭证和 SQL 安全说明
├── src/funnel_diag/
│   ├── cli.py                       # CLI 入口
│   ├── config.py                    # YAML 配置加载和校验
│   ├── credentials.py               # 环境变量凭证解析
│   ├── safety.py                    # SQL 安全检查
│   ├── db.py                        # 数据库查询执行
│   ├── periods.py                   # 日/周/月/季度窗口计算
│   ├── analysis.py                  # 漏斗指标和诊断
│   ├── attribution.py               # 归因规则计算
│   ├── reporting.py                 # Markdown 报告渲染
│   ├── storage.py                   # 可插拔状态存储接口和本地实现
│   └── models.py                    # 数据模型
└── tests/
    └── ...                          # 单元测试和 synthetic fixture
```

## 安装

项目要求 Python `>=3.10`。如果系统默认 `python3` 版本较低，可以使用 Python 3.10 或 3.11 创建虚拟环境。

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
```

如果你不需要运行测试，也可以只安装运行依赖：

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -e .
```

## 快速体验

项目提供了 synthetic snapshots，不需要真实数据库就可以跑通一次周报。

```bash
.venv/bin/python -m funnel_diag.cli run \
  --config-file configs/example-funnel.yaml \
  --period weekly \
  --synthetic-snapshots tests/fixtures/snapshots_top_traffic.json \
  --state-dir .state \
  --anchor-date 2026-07-16
```

这个命令会做几件事：

- 读取 `configs/example-funnel.yaml`。
- 使用 `tests/fixtures/snapshots_top_traffic.json` 里的模拟当前周期和上一周期数据。
- 计算漏斗每一步的当前值、上一周期值、变化比例和转化率变化。
- 输出一份 Markdown 周报到终端。
- 把快照和报告保存到 `.state/`。

## 常用命令

### 校验配置

```bash
.venv/bin/python -m funnel_diag.cli validate-config \
  --config-file configs/example-funnel.yaml
```

校验通过会输出：

```text
config valid
```

校验会检查：

- 必填字段是否存在。
- 漏斗步骤是否至少有 2 步。
- `step_id` 是否重复。
- SQL 是否是只读查询。
- SQL 里是否使用了不允许的占位符。
- 配置中是否出现了禁止的明文密钥字段，例如 `password`、`token`、`secret`、`dsn`、`connection_url`。

### 运行真实数据库报告

先设置配置中声明的环境变量。例如示例配置里使用：

```yaml
username_env: FUNNEL_DB_USERNAME
password_env: FUNNEL_DB_PASSWORD
```

运行前注入：

```bash
export FUNNEL_DB_USERNAME="readonly_user"
export FUNNEL_DB_PASSWORD="your_password"

.venv/bin/python -m funnel_diag.cli run \
  --config-file configs/example-funnel.yaml \
  --period daily \
  --state-dir .state
```

不要把真实用户名和密码写进 YAML 配置文件。配置文件只应该保存环境变量名称。

### 导出本地状态

```bash
.venv/bin/python -m funnel_diag.cli export-state \
  --funnel-id example_registration \
  --state-dir .state
```

这个命令会把本地保存的配置和快照以 JSON 打印出来，方便外部调度器或机器人宿主保存状态。

如果运行环境的文件系统不稳定，例如沙箱关闭后文件会丢失，建议由外部系统负责保存这份导出结果，并在下次运行前恢复状态目录，或者后续实现一个自己的 `StorageBackend`。

## 配置文件说明

示例配置在 [configs/example-funnel.yaml](configs/example-funnel.yaml)。完整字段说明见 [skill/references/config-schema.md](skill/references/config-schema.md)。

一个配置文件主要分为这些部分：

```yaml
funnel_id: example_registration
funnel_name: Example Registration Funnel
version: 1

database:
  db_type: postgresql
  host: db.example.internal
  port: 5432
  database: analytics
  username_env: FUNNEL_DB_USERNAME
  password_env: FUNNEL_DB_PASSWORD
  connect_timeout_seconds: 10
  readonly: true

periods:
  timezone: UTC
  alert_threshold_pct: 10
  conversion_threshold_pp: 2
  uniformity_tolerance_pct: 5

steps:
  - step_id: 1
    step_name: Landing Page Visits
    sql: |
      SELECT COUNT(*) AS value
      FROM landing_events
      WHERE event_date BETWEEN :start_date AND :end_date

  - step_id: 2
    step_name: Form Opens
    sql: |
      SELECT COUNT(*) AS value
      FROM form_events
      WHERE event_date BETWEEN :start_date AND :end_date

attribution:
  dimensions:
    - id: traffic
      name: Traffic
      checks:
        - id: top_volume_change
          type: threshold_pct
          metric: step_value_change_pct
          step_id: 1
          threshold_pct: 10
```

### 顶层字段

`funnel_id` 是漏斗的稳定 ID，会用于状态存储路径。建议使用小写英文、数字、下划线或短横线。

`funnel_name` 是报告里展示的人类可读名称。

`version` 是配置版本号，当前实现不会做复杂迁移，但保留它便于后续升级。

### database

`database` 描述数据源和凭证来源。

字段说明：

- `db_type`：支持 `mysql` 或 `postgresql`。
- `host`：数据库主机。
- `port`：数据库端口。
- `database`：数据库名。
- `username_env`：运行时读取用户名的环境变量名。
- `password_env`：运行时读取密码的环境变量名。
- `connect_timeout_seconds`：连接超时时间。
- `readonly`：语义标记，建议保持 `true`。真正的只读权限需要数据库账号本身保证。

不要在 `database` 中写：

- `username`
- `password`
- `token`
- `secret`
- `dsn`
- `connection_url`

这类字段会被配置校验拒绝。

### periods

`periods` 控制周期比较和告警阈值。

字段说明：

- `timezone`：保留字段，用于表达业务时区。当前窗口计算主要基于传入日期。
- `alert_threshold_pct`：步骤数值变化超过多少百分比时，在报告中标记 `[ALERT]`。
- `conversion_threshold_pp`：相邻步骤转化率变化超过多少个百分点时，认为可能存在步骤效率问题。
- `uniformity_tolerance_pct`：判断所有步骤是否近似同幅度变化的容忍范围。

例如：

```yaml
periods:
  timezone: UTC
  alert_threshold_pct: 10
  conversion_threshold_pp: 2
  uniformity_tolerance_pct: 5
```

含义是：

- 某一步当前值相比上一周期变化超过 10%，报告里会标记 `[ALERT]`。
- 某个相邻转化率下降超过 2 个百分点，会进入步骤效率问题判断。
- 如果各步骤变化幅度都很接近，差异在 5 个百分点以内，更可能被诊断为顶部流量变化。

### steps

`steps` 是漏斗步骤列表，至少需要 2 步。

每一步包含：

- `step_id`：步骤序号，必须唯一。
- `step_name`：报告展示名称。
- `sql`：返回该步骤数值的只读 SQL。

SQL 要求：

- 只能是单条 `SELECT` 或 `WITH ... SELECT`。
- 必须返回一列名为 `value` 的数值。
- 使用 `:start_date` 和 `:end_date` 作为绑定参数。
- 不允许写入、DDL、权限、控制类语句。
- 不要用字符串拼接注入业务参数。

正确示例：

```sql
SELECT COUNT(*) AS value
FROM registration_events
WHERE event_date BETWEEN :start_date AND :end_date
  AND event_name = 'form_submit'
```

不推荐或会被拒绝的示例：

```sql
DELETE FROM table_name
```

```sql
SELECT COUNT(*) AS value FROM events; DROP TABLE events;
```

### attribution

`attribution` 用于配置归因维度。维度和检查规则都来自配置，因此可以扩展到任意业务语义。

示例：

```yaml
attribution:
  dimensions:
    - id: traffic
      name: Traffic
      checks:
        - id: top_volume_change
          type: threshold_pct
          metric: step_value_change_pct
          step_id: 1
          threshold_pct: 10

    - id: conversion
      name: Conversion
      checks:
        - id: conversion_drop
          type: threshold_pp
          metric: conversion_rate_pp_change
          threshold_pp: 2
```

当前支持的规则类型：

- `threshold_pct`：百分比变化超过阈值。
- `threshold_pp`：百分点变化超过阈值。
- `ratio_change`：比例类指标变化超过阈值。

当前实现里的贡献占比是启发式估计：如果多个维度命中规则，会平均分配贡献份额。它适合做报告提示和排查入口，不应该被当作严格因果归因模型。

## 报告层级

### daily

日报偏轻量，只做告警。

包含：

- 每一步当前值。
- 上一周期值。
- 变化百分比。
- 超过阈值的 `[ALERT]` 标记。
- 不做完整归因。

适合每天定时推到外部系统。

### weekly

周报增加基础诊断。

包含：

- 日报里的步骤变化表。
- 相邻步骤转化率。
- 转化率百分点变化。
- 顶部流量变化 vs 步骤效率变化的诊断摘要。

适合每周看漏斗是否有明显结构性异常。

### monthly

月报增加归因和建议。

包含：

- 总体转化率。
- 步骤变化表和转化率变化。
- 诊断摘要。
- 配置化归因维度表。
- 简单建议。

适合做月度复盘和问题定位。

### quarterly

季报在月报基础上增加结构判断。

包含：

- 月报全部内容。
- structural vs. one-off 判断。
- root cause chain 文本。
- P0/P1 优先级建议。

适合做季度复盘、长期趋势判断和治理方向整理。

## 状态存储

默认本地状态目录是 `.state/`。

运行后会生成：

```text
.state/
├── configs/
│   └── <funnel_id>.json
├── snapshots/
│   └── <funnel_id>.jsonl
└── reports/
    └── <funnel_id>/
        └── <period>/
            └── <report_id>.md
```

其中：

- `configs/` 保存配置快照。
- `snapshots/` 保存每次查询得到的步骤数值。
- `reports/` 保存生成的 Markdown 报告。

如果外部运行环境会丢失文件系统，有三种处理方式：

1. 每次运行都由外部系统传入完整 config，并用 `export-state` 把状态导出保存。
2. 把 `--state-dir` 指向一个持久化挂载目录。
3. 实现自己的 `StorageBackend`，把状态保存到数据库、对象存储或其他持久化系统。

## 真实接入建议

接入一个真实漏斗时，建议按这个顺序做：

1. 明确漏斗步骤，保证步骤之间是有顺序的。
2. 为每一步写一条只读 SQL，并确认它返回 `value`。
3. 使用只读数据库账号，并把用户名/密码通过环境变量注入。
4. 先运行 `validate-config`。
5. 用 `--synthetic-snapshots` 跑通报告格式。
6. 再去掉 `--synthetic-snapshots` 连接真实数据库。
7. 将 CLI 集成到外部调度器。
8. 由外部系统负责把 stdout 的 Markdown 报告发送到目标位置。
9. 如果运行环境不保证文件持久化，把 `.state` 导出并保存到外部。

## 本地测试

```bash
.venv/bin/python -m pytest -q
```

当前测试覆盖：

- 配置加载和非法配置拒绝。
- 明文密钥字段拒绝。
- 环境变量凭证解析。
- SQL 只读安全检查。
- 漏斗诊断逻辑。
- 本地状态存储。
- 报告渲染。
- CLI synthetic dry-run。

## 安全原则

- 配置文件只保存环境变量名，不保存密钥值。
- 错误信息只提示缺失哪个环境变量，不打印变量值。
- 只允许只读 SQL。
- 生产数据库账号必须配置为只读。
- 报告中不包含数据库连接信息、用户名、密码或 token。
- 某一步 SQL 查询失败时，不会导致整个报告失败；该步骤会被标记为缺失，其他步骤继续分析。

## 后续可扩展方向

可以在保持核心通用性的前提下继续扩展：

- 增加更多归因规则类型。
- 增加更严格的贡献度估算模型。
- 增加外部 `StorageBackend` 实现。
- 增加更多周期趋势历史分析。
- 增加多漏斗批量运行命令。
- 增加报告模板自定义能力。
- 增加更完整的时区处理。
