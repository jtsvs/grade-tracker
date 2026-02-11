# Course Continuous Assessment Tracker (平时成绩记录系统)

## 🎯 目标

本系统旨在提供一个小型但工程化的平时成绩记录解决方案，实现学生名单导入、平时分记录、汇总统计、导出/查询以及操作留痕审计。系统采用事件驱动（Event-Sourcing）思想，确保所有操作可追溯，当前状态由历史事件计算得出。

## ✨ 功能特性

- **学生名册管理**: 支持从 CSV 文件导入学生名册，以 `student_id` 为唯一主键进行去重。
- **事件驱动成绩记录**: 所有成绩操作（新增、修改、撤销）都作为不可变事件存储，保证数据完整性和可追溯性。
- **灵活的评分项配置**: 评分项目（item）及其可选备注（note_options）可配置化，并支持严格校验。
- **完整的审计日志**: 支持查询单条记录的历史版本及某个学生的所有操作时间线。
- **实时统计与查询**: 可按学生汇总总分，并支持按项目统计。
- **数据导出**: 将汇总结果导出为 CSV 格式。
- **命令行界面 (CLI)**: 提供友好的命令行工具进行所有操作。

## 📦 交付物

- `README.md`: 本文件，包含项目说明、运行指南、数据结构和常见问题。
- `requirements.txt`: Python 项目依赖列表。
- `src/`: 项目核心源代码。
- `tests/`: 自动化测试用例，使用 `pytest`。
- `data/`: 示例数据文件，包括学生名册和成绩记录。
- `configs/`: 项目配置文件，包括评分项配置。
- `scripts/`: 一键启动和自测脚本。
- `SELFTEST_REPORT.md`: 自测报告，记录系统验证过程和结果。

## 🚀 一键运行 (Quick Start)

**前提条件**:
- Python 3.10+ (推荐 3.12)
- `uv` 或 `pip` 包管理器

1.  **克隆仓库 (如果尚未克隆)**:
    ```bash
    git clone https://github.com/jtsvs/grade-tracker.git # 请替换为实际仓库地址
    cd grade-tracker
    ```
2.  **引导安装**:
    ```bash
    ./scripts/bootstrap.sh
    ```
    此脚本将创建 Python 虚拟环境，安装依赖，并初始化数据库和导入示例数据。

3.  **运行自测**:
    ```bash
    ./scripts/selftest.sh
    ```
    此脚本将执行一系列操作（导入名册、添加/修改/撤销记录、查询、导出），并运行所有测试。所有输出将被记录到 `SELFTEST_REPORT.md`。

4.  **开始使用**:
    ```bash
    source .venv/bin/activate
    # 查看所有学生
    python -m grade_tracker list-students
    # 添加一条记录
    python -m grade_tracker add-record --student-id S001 --item 考勤 --score 1.0 --operator teacherA --note 正常
    # 生成学生报告
    python -m grade_tracker student-report --student-id S001
    # 导出汇总
    python -m grade_tracker export-summary exports/summary.csv
    ```

## 🏗️ 项目结构

```
.
├── README.md
├── requirements.txt
├── SELFTEST_REPORT.md (自测生成)
├── configs/
│   └── items.yaml
├── data/
│   ├── roster.sample.csv
│   └── records.sample.csv
├── exports/ (生成报表)
│   └── summary.csv
├── scripts/
│   ├── bootstrap.sh
│   └── selftest.sh
└── src/
    ├── __init__.py
    ├── cli.py        # 命令行接口定义
    ├── config.py     # 配置加载和校验
    ├── database.py   # 数据库连接和初始化
    ├── exceptions.py # 自定义异常
    ├── models.py     # 数据模型定义
    ├── tracker.py    # 核心业务逻辑
    └── utils.py      # 工具函数
└── tests/
    ├── __init__.py
    └── test_*.py     # 自动化测试
```

## 📊 数据结构说明

### `students` 表

存储学生基本信息。

| 字段         | 类型   | 说明                 |
| :----------- | :----- | :------------------- |
| `student_id` | TEXT   | 学生唯一标识（主键） |
| `name`       | TEXT   | 学生姓名             |
| `class`      | TEXT   | 学生班级             |
| `created_at` | TEXT   | 记录创建时间 (ISO)   |

### `records` 表 (事件表)

存储所有平时成绩操作事件，体现事件溯源思想。

| 字段         | 类型      | 说明                                     |
| :----------- | :-------- | :--------------------------------------- |
| `record_id`  | TEXT      | 记录唯一标识 (UUID, 主键)                |
| `student_id` | TEXT      | 学号 (外键: `students.student_id`)       |
| `item`       | TEXT      | 评分项 (如 "考勤", "作业")               |
| `score`      | REAL      | 分值                                     |
| `timestamp`  | TEXT      | 事件时间 (ISO)                           |
| `note`       | TEXT      | 备注 (如 "正常", "迟到", "优秀")         |
| `operator`   | TEXT      | 操作者 (如 "teacherA")                   |
| `action`     | TEXT      | 操作类型 (`add`, `update`, `revoke`)     |
| `parent_id`  | TEXT      | 若为 `update/revoke`，指向原 `record_id` |
| `version`    | INTEGER   | 记录版本号，从 1 开始递增                |

### `current_records` 视图 (用于查询当前有效成绩)

此视图根据 `records` 表中的事件链，计算并呈现每个评分项的当前有效状态。

**伪逻辑**:
对于每个 `record_id` 的事件链：
1.  如果链中存在 `action = 'revoke'` 的事件，则整个链无效，不包含在视图中。
2.  否则，选择该链中 `version` 最大的那条记录作为当前有效记录。

## ⁉️ 常见问题 (FAQ)

### 1. `student_id` 重复导入时如何处理？
当通过 CSV 导入学生名册时，如果遇到 `student_id` 重复的行：
- **当前策略**: 系统将拒绝导入该重复学生的数据，并给出明确提示。若需更新学生信息，请使用专门的更新命令或手动编辑数据库。

### 2. 成绩可以随意修改吗？
不可以。为了保证审计完整性，成绩修改（`update`）不会直接覆盖原有数据，而是会生成一条新的事件记录，其 `version` 递增，并指向被修改的原记录。原记录保持不变，但其状态将变为“历史版本”。

### 3. 如何查看某个成绩的历史记录？
使用 `record-history --record-id <record_id>` 命令，系统将输出该 `record_id` 对应的所有历史事件版本。

### 4. `item` 和 `note` 的校验规则是怎样的？
- `item` 必须在 `configs/items.yaml` 中预先定义。
- `note` 必须是对应 `item` 在 `configs/items.yaml` 中 `note_options` 列表中的一个值。
- 不符合规则的 `add-record` 或 `update-record` 操作将被拒绝。

### 5. `selfhosted/claude-opus-4-6-20260201` 是什么？
这是当前 OpenClaw 配置中，你所使用的 self-hosted 大语言模型，也是我们进行本次 DEMO 所依赖的模型。它在系统中被视为功能最强大的模型。

### 6. 项目如何设置不同的评分策略？
目前系统默认采用 `sum(score)` 策略。未来可以通过修改 `configs/items.yaml` 中的 `scoring_strategy` 字段，并扩展 `tracker.py` 中的统计逻辑来实现加权平均等复杂策略。

## 许可证

MIT License (示例项目，可自行修改)