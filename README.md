# 反向转诊可行性评估工具

## 项目简介

**反向转诊可行性评估工具**（reverse-referral-assessor）是一款面向医院管理层、医保办、临床科室的 CLI + Web 可视化工具。输入患者病情、护理需求、下级医院设备能力，输出是否适合下转的风险评分和下转建议。

### 核心功能

- **多维度加权评分引擎**：患者护理需求、机构接收能力、风险系数、距离因素、患者意愿五大维度
- **CLI 彩色输出**：基于 Click + Rich，支持实时进度条和颜色分级
- **批量评估**：支持 CSV 导入/导出，可一次评估多名患者
- **SQLite 历史记录**：完整保存每次评估记录，支持历史查询和导出
- **HTML 可视化看板**：评估结果列表、雷达图、饼图、趋势图，支持时间范围筛选

### 应用场景

- 医联体/医共体内双向转诊决策支持
- 医保办审核下转患者可行性
- 临床科室评估患者是否适合下转
- 等级评审/飞行检查的自查工具

## 技术栈

| 组件 | 技术 | 用途 |
|------|------|------|
| CLI 框架 | Click | 命令行接口 |
| 彩色输出 | Rich | 富文本终端输出 |
| 数据库 | SQLite | 评估历史存储 |
| Web 框架 | Flask | API 后端服务 |
| 可视化 | Chart.js | 看板图表 |

## 快速开始

### 安装依赖

```bash
cd reverse-referral-assessor
pip install -r requirements.txt
```

### 依赖说明

- `click` - CLI 框架
- `rich` - 彩色输出
- `sqlite-utils` - SQLite 操作
- `pyyaml` - YAML 配置解析
- `jinja2` - 模板引擎
- `flask` - 轻量 Web 后端

## 使用方法

### 单个患者评估

```bash
python cli.py eval --patient-data '{"nursing_level": 3, "adl_score": 60, "complications": 1, "stability": "stable"}'
```

### 批量评估

```bash
python cli.py batch --input data/patients_sample.csv
```

### 查看历史记录

```bash
python cli.py report --risk-level "high"
```

### 查看当前配置

```bash
python cli.py config show
```

### 临时修改权重（运行时覆盖）

```bash
python cli.py config set patient_weight 0.3
```

### 重置为默认配置

```bash
python cli.py config reset
```

### 启动可视化看板

```bash
python api_server.py
# 然后在浏览器打开 templates/dashboard.html
```

## API 接口

启动 API 服务器后（`python api_server.py`），提供以下接口：

### GET /api/assessments

查询历史评估记录（支持分页）

```
GET /api/assessments?page=1&limit=20
```

### GET /api/summary

获取统计摘要

```
GET /api/summary
```

响应示例：
```json
{
  "total": 100,
  "by_risk_level": {"high": 10, "medium": 30, "low": 60},
  "avg_score": 12.5
}
```

### POST /api/assess

提交新评估

```
POST /api/assess
Content-Type: application/json

{
  "patient": {"nursing_level": 3, "adl_score": 60, "complications": 1, "stability": "stable"},
  "institution": {"empty_beds": 15, "equipment_score": 4, "nurse_ratio": "1:6", "department_coverage": 3},
  "risk_factors": {"urgency": "stable", "return_history": 0},
  "distance": {"travel_time": 45, "patient_willingness": "agree"}
}
```

### POST /api/batch

批量提交评估

```
POST /api/batch
Content-Type: application/json

{
  "cases": [
    {"patient": {...}, "institution": {...}, "risk_factors": {...}, "distance": {...}},
    ...
  ]
}
```

## 配置说明

配置文件：`config.yaml`

评估维度权重：
- `patient_weight` - 患者护理需求权重
- `institution_weight` - 机构能力权重
- `risk_weight` - 风险系数权重
- `distance_weight` - 距离因素权重
- `willingness_weight` - 患者意愿权重

权重之和须为 1.0，支持通过 CLI 参数临时覆盖。

## 项目结构

```
reverse-referral-assessor/
├── .gitignore
├── README.md
├── requirements.txt
├── config.yaml
├── .env.example
├── buymeacoffee.png
├── cli.py
├── api_server.py
├── config_loader.py
├── scoring_engine.py
├── db.py
├── llm_advisor.py
├── models/
│   ├── __init__.py
│   ├── patient.py
│   ├── institution.py
│   ├── case.py
│   └── result.py
├── evaluation/
│   ├── __init__.py
│   ├── patient_evaluator.py
│   ├── institution_evaluator.py
│   └── risk_evaluator.py
├── cli/
│   └── rich_output.py
├── templates/
│   └── dashboard.html
└── data/
    ├── patients_sample.csv
    ├── institutions_sample.csv
    └── test_cases.csv
```

## 评估维度说明

### 1. 患者护理需求（权重可配置）
- 护理等级：1-5 级（自理 → 完全依赖）
- ADL 评分：Barthel 指数映射到 1-5 分
- 并发症数：0 个=0分，1-2 个=2分，3+ 个=3分
- 病情稳定度：稳定=5分，相对稳定=3分，不稳定=1分

### 2. 机构接收能力（权重可配置）
- 空床率：≥30%=5分，20-29%=4分，10-19%=3分，5-9%=2分，<5%=1分
- 设备能力：根据设备列表和可用性映射
- 护理配比：≥1:4=5分，≥1:6=4分，≥1:8=3分，<1:8=1分
- 科室覆盖：转诊目标科室在大医院存在=3分，在下级医院也存在=5分

### 3. 风险系数（权重可配置）
- 病情紧急度：稳定期=5分，观察期=3分，急症=1分
- 既往返诊记录：无返诊=5分，1次=3分，≥2次=1分

### 4. 距离因素（权重可配置）
- 转诊耗时：<30分钟=5分，30-60分钟=4分，60-120分钟=3分，>120分钟=1分

### 5. 患者意愿（权重可配置）
- 患方意愿：同意=5分，犹豫=3分，拒绝=1分

## 评分结果

| 总分区间 | 风险分级 | 下转建议 |
|----------|----------|----------|
| ≥ 15 | 低风险 | ✅ 适合下转 |
| 10-14 | 中风险 | ⚠️ 谨慎下转，建议进一步评估 |
| < 10 | 高风险 | ❌ 暂不适合下转 |

### 评估维度权重

默认权重配置（可在 `config.yaml` 中修改）：

| 维度 | 默认权重 | 说明 |
|------|----------|------|
| 患者护理需求 | 0.25 | 护理等级、ADL、并发症、稳定性 |
| 机构接收能力 | 0.25 | 空床率、设备、护理配比、科室覆盖 |
| 风险系数 | 0.20 | 病情紧急度、既往返诊记录 |
| 距离因素 | 0.15 | 转诊耗时 |
| 患者意愿 | 0.15 | 患方配合度 |

权重之和必须等于 1.0。

## 常见问题

### Q: 批量评估的 CSV 格式是什么？

CSV 需要包含以下列：`nursing_level`, `adl_score`, `complications`, `stability`, `empty_beds`, `equipment_score`, `nurse_ratio`, `department_coverage`, `urgency`, `return_history`, `travel_time`, `patient_willingness`。参考 `data/patients_sample.csv`。

### Q: API 服务器无法启动？

检查端口是否被占用：`lsof -i :5000`（Linux）或 `netstat -ano | findstr :5000`（Windows）。

### Q: 如何查看所有 CLI 命令？

```bash
python cli.py --help
python cli.py eval --help
python cli.py batch --help
python cli.py report --help
python cli.py config --help
```

## License

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |