# Reverse Referral Feasibility Assessment Tool

## Project Overview

**Reverse Referral Feasibility Assessment Tool** (reverse-referral-assessor) is a CLI + Web visualization tool designed for hospital management, medical insurance offices, and clinical departments. Input patient conditions, nursing needs, and lower-level hospital equipment capabilities to receive a risk score and downgrade recommendation.

### Core Features

- **Multi-dimensional Weighted Scoring Engine**: Five dimensions - patient nursing needs, institutional receiving capacity, risk factors, distance factors, and patient willingness
- **CLI Color Output**: Based on Click + Rich, supporting real-time progress bars and color-coded levels
- **Batch Assessment**: CSV import/export support, assess multiple patients at once
- **SQLite History**: Complete preservation of all assessment records with historical queries and exports
- **HTML Visualization Dashboard**: Assessment results list, radar charts, pie charts, trend charts with time range filtering

### Use Cases

- Decision support for bidirectional referral within medical alliances/medical communities
- Feasibility review for downgrade patients by medical insurance offices
- Clinical department assessment of patient suitability for downgrade
- Self-inspection tool for grade review/flying inspections

## Tech Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| CLI Framework | Click | Command-line interface |
| Color Output | Rich | Rich text terminal output |
| Database | SQLite | Assessment history storage |
| Web Framework | Flask | API backend service |
| Visualization | Chart.js | Dashboard charts |

## Quick Start

### Install Dependencies

```bash
cd reverse-referral-assessor
pip install -r requirements.txt
```

### Dependency Description

- `click` - CLI framework
- `rich` - Color output
- `sqlite-utils` - SQLite operations
- `pyyaml` - YAML configuration parsing
- `jinja2` - Template engine
- `flask` - Lightweight Web backend

## Usage

### Single Patient Assessment

```bash
python cli.py eval --patient-data '{"nursing_level": 3, "adl_score": 60, "complications": 1, "stability": "stable"}'
```

### Batch Assessment

```bash
python cli.py batch --input data/patients_sample.csv
```

### View Historical Records

```bash
python cli.py report --risk-level "high"
```

### View Current Configuration

```bash
python cli.py config show
```

### Temporary Weight Override (runtime override)

```bash
python cli.py config set patient_weight 0.3
```

### Reset to Default Configuration

```bash
python cli.py config reset
```

### Start Visualization Dashboard

```bash
python api_server.py
# Then open templates/dashboard.html in browser
```

## API Endpoints

After starting the API server (`python api_server.py`), the following endpoints are available:

### GET /api/assessments

Query historical assessment records (pagination supported)

```
GET /api/assessments?page=1&limit=20
```

### GET /api/summary

Get statistical summary

```
GET /api/summary
```

Example response:
```json
{
  "total": 100,
  "by_risk_level": {"high": 10, "medium": 30, "low": 60},
  "avg_score": 12.5
}
```

### POST /api/assess

Submit new assessment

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

Batch submit assessments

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

## Configuration

Configuration file: `config.yaml`

Assessment dimension weights:
- `patient_weight` - Patient nursing needs weight
- `institution_weight` - Institutional capacity weight
- `risk_weight` - Risk factor weight
- `distance_weight` - Distance factor weight
- `willingness_weight` - Patient willingness weight

Sum of weights must equal 1.0, supports temporary override via CLI parameters.

## Project Structure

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

## Assessment Dimensions

### 1. Patient Nursing Needs (configurable weight)
- Nursing level: 1-5 (self-care → complete dependence)
- ADL score: Barthel index mapped to 1-5 points
- Complications: 0=0pts, 1-2=2pts, 3+=3pts
- Condition stability: Stable=5pts, relatively stable=3pts, unstable=1pt

### 2. Institutional Receiving Capacity (configurable weight)
- Empty bed rate: ≥30%=5pts, 20-29%=4pts, 10-19%=3pts, 5-9%=2pts, <5%=1pt
- Equipment capability: Mapped based on equipment list and availability
- Nursing ratio: ≥1:4=5pts, ≥1:6=4pts, ≥1:8=3pts, <1:8=1pt
- Department coverage: Target department exists in large hospital=3pts, also exists in lower-level hospital=5pts

### 3. Risk Factors (configurable weight)
- Condition urgency: Stable period=5pts, observation period=3pts, emergency=1pt
- Previous return visit history: No return=5pts, 1 time=3pts, ≥2 times=1pt

### 4. Distance Factors (configurable weight)
- Transfer time: <30min=5pts, 30-60min=4pts, 60-120min=3pts, >120min=1pt

### 5. Patient Willingness (configurable weight)
- Patient willingness: Agree=5pts, Hesitant=3pts, Refuse=1pt

## Scoring Results

| Score Range | Risk Level | Downgrade Recommendation |
|-------------|------------|--------------------------|
| ≥ 15 | Low risk | ✅ Suitable for downgrade |
| 10-14 | Medium risk | ⚠️ Proceed with caution, further evaluation recommended |
| < 10 | High risk | ❌ Not currently suitable for downgrade |

### Assessment Dimension Weights

Default weight configuration (modifiable in `config.yaml`):

| Dimension | Default Weight | Description |
|-----------|-----------------|-------------|
| Patient nursing needs | 0.25 | Nursing level, ADL, complications, stability |
| Institutional receiving capacity | 0.25 | Empty bed rate, equipment, nursing ratio, department coverage |
| Risk factors | 0.20 | Condition urgency, previous return visits |
| Distance factors | 0.15 | Transfer time |
| Patient willingness | 0.15 | Patient cooperation |

Sum of weights must equal 1.0.

## FAQ

### Q: What is the CSV format for batch assessment?

CSV must contain columns: `nursing_level`, `adl_score`, `complications`, `stability`, `empty_beds`, `equipment_score`, `nurse_ratio`, `department_coverage`, `urgency`, `return_history`, `travel_time`, `patient_willingness`. Refer to `data/patients_sample.csv`.

### Q: API server won't start?

Check if port is occupied: `lsof -i :5000` (Linux) or `netstat -ano | findstr :5000` (Windows).

### Q: How to view all CLI commands?

```bash
python cli.py --help
python cli.py eval --help
python cli.py batch --help
python cli.py report --help
python cli.py config --help
```

## License

MIT License