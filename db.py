"""
SQLite 数据库操作模块 - 存储和查询评估历史记录
"""
import csv
import json
import os
import sqlite3
from datetime import datetime
from typing import Dict, List, Optional, Tuple

# 数据库文件路径
DB_PATH = os.path.join(os.path.dirname(__file__), "data", "assessments.db")


def get_db_path() -> str:
    """获取数据库文件路径"""
    return DB_PATH


def init_db(db_path: Optional[str] = None) -> None:
    """初始化数据库和表结构

    Args:
        db_path: 数据库路径，如果为None则使用默认路径
    """
    if db_path is None:
        db_path = get_db_path()

    # 确保data目录存在
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # 创建评估历史表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS assessment_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id TEXT NOT NULL,
            total_score REAL NOT NULL,
            risk_level TEXT NOT NULL,
            dimension_scores TEXT NOT NULL,
            dimension_weights TEXT,
            can_referral INTEGER NOT NULL,
            suggestion TEXT,
            patient_data TEXT,
            institution_data TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 创建索引以加速查询
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_case_id ON assessment_history(case_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_risk_level ON assessment_history(risk_level)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_created_at ON assessment_history(created_at)
    """)

    conn.commit()
    conn.close()


def save_assessment(
    case_id: str,
    total_score: float,
    risk_level: str,
    dimension_scores: Dict[str, float],
    can_referral: bool,
    suggestion: str,
    dimension_weights: Optional[Dict[str, float]] = None,
    patient_data: Optional[Dict] = None,
    institution_data: Optional[Dict] = None,
    db_path: Optional[str] = None
) -> int:
    """保存评估结果到数据库

    Args:
        case_id: 案例ID
        total_score: 总分
        risk_level: 风险分级
        dimension_scores: 维度得分字典
        can_referral: 是否建议下转
        suggestion: 下转建议
        dimension_weights: 维度权重字典（可选）
        patient_data: 患者数据字典（可选）
        institution_data: 机构数据字典（可选）
        db_path: 数据库路径（可选）

    Returns:
        int: 插入记录的ID
    """
    if db_path is None:
        db_path = get_db_path()

    # 确保数据库已初始化
    if not os.path.exists(db_path):
        init_db(db_path)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO assessment_history (
            case_id, total_score, risk_level, dimension_scores,
            dimension_weights, can_referral, suggestion,
            patient_data, institution_data, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        case_id,
        total_score,
        risk_level,
        json.dumps(dimension_scores, ensure_ascii=False),
        json.dumps(dimension_weights, ensure_ascii=False) if dimension_weights else None,
        1 if can_referral else 0,
        suggestion,
        json.dumps(patient_data, ensure_ascii=False) if patient_data else None,
        json.dumps(institution_data, ensure_ascii=False) if institution_data else None,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))

    record_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return record_id


def get_history(
    db_path: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    risk_level: Optional[str] = None,
    case_id: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None
) -> Tuple[List[Dict], int]:
    """查询历史评估记录

    Args:
        db_path: 数据库路径
        limit: 返回记录数量限制
        offset: 偏移量（分页）
        risk_level: 按风险分级过滤（可选）
        case_id: 按案例ID过滤（可选）
        from_date: 起始日期，格式 YYYY-MM-DD（可选）
        to_date: 结束日期，格式 YYYY-MM-DD（可选）

    Returns:
        Tuple[List[Dict], int]: (记录列表, 总记录数)
    """
    if db_path is None:
        db_path = get_db_path()

    if not os.path.exists(db_path):
        return [], 0

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # 构建查询条件
    conditions = []
    params = []

    if risk_level:
        conditions.append("risk_level = ?")
        params.append(risk_level)

    if case_id:
        conditions.append("case_id = ?")
        params.append(case_id)

    if from_date:
        conditions.append("created_at >= ?")
        params.append(f"{from_date} 00:00:00")

    if to_date:
        conditions.append("created_at <= ?")
        params.append(f"{to_date} 23:59:59")

    where_clause = " AND ".join(conditions) if conditions else "1=1"

    # 查询总记录数
    cursor.execute(f"SELECT COUNT(*) as cnt FROM assessment_history WHERE {where_clause}", params)
    total_count = cursor.fetchone()["cnt"]

    # 查询记录列表
    query = f"""
        SELECT * FROM assessment_history
        WHERE {where_clause}
        ORDER BY created_at DESC
        LIMIT ? OFFSET ?
    """
    cursor.execute(query, params + [limit, offset])

    rows = cursor.fetchall()
    records = []

    for row in rows:
        record = {
            "id": row["id"],
            "case_id": row["case_id"],
            "total_score": row["total_score"],
            "risk_level": row["risk_level"],
            "dimension_scores": json.loads(row["dimension_scores"]),
            "dimension_weights": json.loads(row["dimension_weights"]) if row["dimension_weights"] else None,
            "can_referral": bool(row["can_referral"]),
            "suggestion": row["suggestion"],
            "patient_data": json.loads(row["patient_data"]) if row["patient_data"] else None,
            "institution_data": json.loads(row["institution_data"]) if row["institution_data"] else None,
            "created_at": row["created_at"]
        }
        records.append(record)

    conn.close()

    return records, total_count


def export_history_csv(
    output_path: str,
    db_path: Optional[str] = None,
    risk_level: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None
) -> int:
    """导出历史数据为CSV

    Args:
        output_path: 输出CSV文件路径
        db_path: 数据库路径（可选）
        risk_level: 按风险分级过滤（可选）
        from_date: 起始日期，格式 YYYY-MM-DD（可选）
        to_date: 结束日期，格式 YYYY-MM-DD（可选）

    Returns:
        int: 导出的记录数量
    """
    # 先获取所有符合条件的记录
    records, _ = get_history(
        db_path=db_path,
        limit=100000,  # 大量导出
        offset=0,
        risk_level=risk_level,
        from_date=from_date,
        to_date=to_date
    )

    if not records:
        return 0

    # 写入CSV
    with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)

        # 写入表头
        writer.writerow([
            "ID", "案例ID", "总分", "风险分级", "建议下转",
            "护理需求得分", "机构能力得分", "风险系数得分", "距离因素得分", "患方意愿得分",
            "建议", "评估时间"
        ])

        # 写入数据行
        for record in records:
            dim_scores = record["dimension_scores"]
            writer.writerow([
                record["id"],
                record["case_id"],
                record["total_score"],
                record["risk_level"],
                "是" if record["can_referral"] else "否",
                dim_scores.get("patient_needs", ""),
                dim_scores.get("institution_capacity", ""),
                dim_scores.get("risk_factors", ""),
                dim_scores.get("distance", ""),
                dim_scores.get("patient_willingness", ""),
                record["suggestion"],
                record["created_at"]
            ])

    return len(records)


def delete_old_assessments(days: int = 90, db_path: Optional[str] = None) -> int:
    """删除指定天数之前的评估记录

    Args:
        days: 保留天数
        db_path: 数据库路径（可选）

    Returns:
        int: 删除的记录数量
    """
    if db_path is None:
        db_path = get_db_path()

    if not os.path.exists(db_path):
        return 0

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cutoff_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    from datetime import timedelta
    cutoff_date = (cutoff_date - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")

    cursor.execute(
        "DELETE FROM assessment_history WHERE created_at < ?",
        (cutoff_date,)
    )

    deleted_count = cursor.rowcount
    conn.commit()
    conn.close()

    return deleted_count


def get_statistics(db_path: Optional[str] = None) -> Dict:
    """获取统计摘要

    Args:
        db_path: 数据库路径（可选）

    Returns:
        Dict: 统计摘要字典
    """
    if db_path is None:
        db_path = get_db_path()

    if not os.path.exists(db_path):
        return {
            "total_count": 0,
            "risk_level_distribution": {},
            "average_score": 0,
            "recent_trend": []
        }

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # 总记录数
    cursor.execute("SELECT COUNT(*) as cnt FROM assessment_history")
    total_count = cursor.fetchone()["cnt"]

    # 风险分级分布
    cursor.execute("""
        SELECT risk_level, COUNT(*) as cnt
        FROM assessment_history
        GROUP BY risk_level
    """)
    risk_distribution = {row["risk_level"]: row["cnt"] for row in cursor.fetchall()}

    # 平均分
    cursor.execute("SELECT AVG(total_score) as avg_score FROM assessment_history")
    avg_score = cursor.fetchone()["avg_score"] or 0

    # 最近趋势（按天统计最近7天）
    cursor.execute("""
        SELECT DATE(created_at) as date, COUNT(*) as cnt, AVG(total_score) as avg_score
        FROM assessment_history
        WHERE created_at >= DATE('now', '-7 days')
        GROUP BY DATE(created_at)
        ORDER BY date
    """)
    recent_trend = [
        {"date": row["date"], "count": row["cnt"], "avg_score": row["avg_score"]}
        for row in cursor.fetchall()
    ]

    conn.close()

    return {
        "total_count": total_count,
        "risk_level_distribution": risk_distribution,
        "average_score": round(avg_score, 2),
        "recent_trend": recent_trend
    }


if __name__ == "__main__":
    # 测试数据库操作
    print("=== 数据库初始化测试 ===")
    init_db()
    print(f"数据库路径: {get_db_path()}")
    print("数据库初始化完成")

    print("\n=== 保存测试 ===")
    # 保存一条测试记录
    record_id = save_assessment(
        case_id="TEST001",
        total_score=17.5,
        risk_level="suitable",
        dimension_scores={
            "patient_needs": 4.0,
            "institution_capacity": 4.0,
            "risk_factors": 4.0,
            "distance": 4.0,
            "patient_willingness": 3.5
        },
        can_referral=True,
        suggestion="评估结果显示该患者适合下转至下级医院继续康复治疗。",
        dimension_weights={
            "patient_needs": 0.25,
            "institution_capacity": 0.20,
            "risk_factors": 0.25,
            "distance": 0.15,
            "patient_willingness": 0.15
        },
        patient_data={"nursing_level": 3, "adl_score": 60},
        institution_data={"bed_availability_rate": 30, "equipment_score": 4}
    )
    print(f"保存记录ID: {record_id}")

    print("\n=== 查询测试 ===")
    records, total = get_history(limit=10)
    print(f"总记录数: {total}")
    for r in records:
        print(f"  - {r['case_id']}: {r['total_score']}分, {r['risk_level']}")

    print("\n=== 统计摘要测试 ===")
    stats = get_statistics()
    print(f"统计摘要: {stats}")

    print("\n=== CSV导出测试 ===")
    csv_path = os.path.join(os.path.dirname(__file__), "data", "test_export.csv")
    count = export_history_csv(csv_path)
    print(f"导出记录数: {count}")

    print("\n数据库测试完成!")