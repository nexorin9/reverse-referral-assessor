"""
反向转诊可行性评估工具 - Flask API 后端

提供数据接口供 HTML 可视化看板使用：
- GET /api/assessments - 查询历史评估列表
- GET /api/summary - 获取统计摘要
- POST /api/assess - 接收新评估请求
- POST /api/batch - 接收批量评估请求
"""

import os
import sys
from pathlib import Path
from typing import Optional, Dict, Any, List
import json

from flask import Flask, request, jsonify, send_from_directory
import yaml

# 处理相对导入和绝对导入
if __name__ == "__main__" or not __package__:
    from models.case import ReferralCase
    from models.patient import PatientData
    from models.institution import InstitutionData
    from scoring_engine import ScoringEngine
    from config_loader import load_config, ConfigLoader
    from db import init_db, save_assessment, get_history
    from llm_advisor import generate_advice
else:
    from .models.case import ReferralCase
    from .models.patient import PatientData
    from .models.institution import InstitutionData
    from .scoring_engine import ScoringEngine
    from .config_loader import load_config, ConfigLoader
    from .db import init_db, save_assessment, get_history
    from .llm_advisor import generate_advice


app = Flask(__name__, static_folder="templates", static_url_path="")
app.config["JSON_AS_ASCII"] = False

# 配置
DATA_DIR = Path("data")
DB_PATH = DATA_DIR / "assessments.db"


def get_config_path() -> str:
    """获取配置文件路径"""
    if os.path.exists("config.yaml"):
        return "config.yaml"
    elif os.path.exists("../config.yaml"):
        return "../config.yaml"
    return "config.yaml"


@app.route("/")
def index():
    """返回 HTML 看板"""
    return send_from_directory("templates", "dashboard.html")


@app.route("/api/health")
def health():
    """健康检查接口"""
    return jsonify({"status": "ok", "service": "reverse-referral-assessor"})


@app.route("/api/assessments", methods=["GET"])
def get_assessments():
    """查询历史评估列表

    Query Parameters:
        page: 页码（默认1）
        limit: 每页数量（默认20）
        risk_level: 风险分级过滤（可选）
        from_date: 起始日期（可选，YYYY-MM-DD）
        to_date: 结束日期（可选，YYYY-MM-DD）
        case_id: 案例ID精确查询（可选）

    Returns:
        JSON: {
            "data": [...],
            "pagination": {
                "page": 1,
                "limit": 20,
                "total": 100,
                "total_pages": 5
            }
        }
    """
    try:
        # 解析查询参数
        page = int(request.args.get("page", 1))
        limit = min(int(request.args.get("limit", 20)), 100)
        risk_level = request.args.get("risk_level")
        from_date = request.args.get("from_date")
        to_date = request.args.get("to_date")
        case_id = request.args.get("case_id")

        # 构建过滤条件
        filters = {}
        if risk_level and risk_level != "all":
            filters["risk_level"] = risk_level
        if from_date:
            filters["from_date"] = from_date
        if to_date:
            filters["to_date"] = to_date
        if case_id:
            filters["case_id"] = case_id

        # 查询数据
        offset = (page - 1) * limit
        history, total = get_history(**filters, limit=limit, offset=offset)

        return jsonify({
            "data": history,
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "total_pages": (total + limit - 1) // limit if total > 0 else 0
            }
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/summary", methods=["GET"])
def get_summary():
    """获取统计摘要

    Query Parameters:
        from_date: 起始日期（可选）
        to_date: 结束日期（可选）

    Returns:
        JSON: {
            "total_assessments": 100,
            "risk_distribution": {
                "suitable": 30,
                "low": 25,
                "medium": 30,
                "high": 15
            },
            "average_score": 12.5,
            "trend": [
                {"date": "2024-01", "count": 10, "avg_score": 11.2},
                ...
            ]
        }
    """
    try:
        from_date = request.args.get("from_date")
        to_date = request.args.get("to_date")

        filters = {}
        if from_date:
            filters["from_date"] = from_date
        if to_date:
            filters["to_date"] = to_date

        # 获取所有历史记录用于统计
        history, _ = get_history(**filters, limit=10000, offset=0)

        if not history:
            return jsonify({
                "total_assessments": 0,
                "risk_distribution": {"suitable": 0, "low": 0, "medium": 0, "high": 0},
                "average_score": 0,
                "trend": []
            })

        #统计风险分布
        risk_dist = {"suitable": 0, "low": 0, "medium": 0, "high": 0}
        total_score = 0.0

        for record in history:
            risk_level = record.get("risk_level", "medium")
            if risk_level in risk_dist:
                risk_dist[risk_level] += 1
            total_score += record.get("total_score", 0)

        avg_score = total_score / len(history) if history else 0

        # 简化趋势计算（按月）
        trend = []
        monthly_data = {}
        for record in history:
            eval_time = record.get("evaluation_time", "")
            if eval_time:
                month = eval_time[:7]  # YYYY-MM
                if month not in monthly_data:
                    monthly_data[month] = {"count": 0, "total_score": 0}
                monthly_data[month]["count"] += 1
                monthly_data[month]["total_score"] += record.get("total_score", 0)

        for month in sorted(monthly_data.keys()):
            data = monthly_data[month]
            trend.append({
                "date": month,
                "count": data["count"],
                "avg_score": round(data["total_score"] / data["count"], 2)
            })

        return jsonify({
            "total_assessments": len(history),
            "risk_distribution": risk_dist,
            "average_score": round(avg_score, 2),
            "trend": trend
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/assess", methods=["POST"])
def assess():
    """接收新评估请求

    Request Body (JSON):
        {
            "patient": {
                "patient_id": "P001",
                "nursing_level": 3,
                "adl_score": 60,
                "complications": 1,
                "stability": "stable"
            },
            "institution": {
                "institution_id": "I001",
                "name": "某市人民医院",
                "bed_availability": 30,
                "equipment_score": 3,
                "nurse_ratio": "1:6",
                "department_coverage": ["内科", "外科"],
                "available_equipment": ["心电图", "X光"]
            },
            "risk_coefficient": "stable_period",
            "return_visit_history": 0,
            "transfer_time_minutes": 60,
            "patient_willingness": "agree"
        }

    Returns:
        JSON: EvaluationResult
    """
    try:
        data = request.get_json()

        if not data:
            return jsonify({"error": "请求数据不能为空"}), 400

        # 解析患者数据 - 创建符合evaluate方法期望的字典
        patient_dict = data.get("patient", {})
        patient_data_for_eval = {
            "nursing_level": patient_dict.get("nursing_level", 3),
            "adl_score": patient_dict.get("adl_score", 60),
            "complications_count": patient_dict.get("complications", 0),
            "stability": patient_dict.get("stability", "stable")
        }

        # 创建PatientData对象用于存储
        patient = PatientData(
            patient_id=patient_dict.get("patient_id", "unknown"),
            nursing_level=patient_data_for_eval["nursing_level"],
            adl_score=patient_data_for_eval["adl_score"],
            complications_count=patient_data_for_eval["complications_count"],
            condition_stability=patient_data_for_eval["stability"]
        )

        # 解析机构数据 - 创建符合evaluate方法期望的字典
        institution_dict = data.get("institution", {})
        patient_departments = institution_dict.get("department_coverage", [])
        large_hospital_deps = institution_dict.get("large_hospital_departments", patient_departments)
        small_hospital_deps = institution_dict.get("small_hospital_departments", patient_departments)

        institution_data_for_eval = {
            "bed_availability_rate": institution_dict.get("bed_availability", 30),
            "equipment_score": institution_dict.get("equipment_score", 3),
            "nurse_to_bed_ratio": institution_dict.get("nurse_ratio", "1:6"),
            "target_department": institution_dict.get("target_department", "内科"),
            "large_hospital_departments": large_hospital_deps,
            "small_hospital_departments": small_hospital_deps
        }

        # 创建InstitutionData对象用于存储
        institution = InstitutionData(
            institution_id=institution_dict.get("institution_id", "unknown"),
            name=institution_dict.get("name", "未知机构"),
            bed_availability_rate=institution_data_for_eval["bed_availability_rate"],
            equipment_score=institution_data_for_eval["equipment_score"],
            nurse_to_bed_ratio=institution_data_for_eval["nurse_to_bed_ratio"],
            departments=patient_departments,
            target_department=institution_data_for_eval["target_department"]
        )

        # 创建案例
        case = ReferralCase(
            case_id=data.get("case_id", f"CASE_{len(history) if 'history' in dir() else 0}"),
            patient=patient,
            institution=institution,
            risk_coefficient=data.get("risk_coefficient", "stable_period"),
            return_visit_history=data.get("return_visit_history", 0),
            transfer_time_minutes=data.get("transfer_time_minutes", 60),
            patient_willingness=data.get("patient_willingness", "agree")
        )

        #加载配置并执行评估
        config_path = get_config_path()
        config_loader = ConfigLoader(config_path)
        config = config_loader.load()

        engine = ScoringEngine(config)
        result = engine.evaluate(case, patient_data_for_eval, institution_data_for_eval)

        # 生成 LLM 建议（当评估结果为谨慎下转或暂不适合时）
        if result.risk_level in ["low", "medium", "high"]:
            try:
                llm_advice = generate_advice(result)
                if llm_advice:
                    result.suggestion = llm_advice
            except Exception:
                pass

        # 保存到数据库
        try:
            save_assessment(
                case_id=result.case_id,
                total_score=result.total_score,
                risk_level=result.risk_level,
                dimension_scores=result.dimension_scores,
                can_referral=result.can_referral,
                suggestion=result.suggestion,
                patient_data=patient.to_dict(),
                institution_data=institution.to_dict()
            )
        except Exception as db_err:
            print(f"警告：保存评估结果失败: {db_err}", file=sys.stderr)

        return jsonify(result.to_dict())

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/batch", methods=["POST"])
def batch_assess():
    """接收批量评估请求

    Request Body (JSON):
        {
            "cases": [
                { patient, institution, ... },
                ...
            ]
        }

    Returns:
        JSON: {
            "results": [...],
            "summary": {
                "suitable": 10,
                "low": 5,
                "medium": 3,
                "high": 2
            }
        }
    """
    try:
        data = request.get_json()
        cases_data = data.get("cases", [])

        if not cases_data:
            return jsonify({"error": "案例数据不能为空"}), 400

        # 加载配置
        config_path = get_config_path()
        config_loader = ConfigLoader(config_path)
        config = config_loader.load()
        engine = ScoringEngine(config)

        results = []
        summary = {"suitable": 0, "low": 0, "medium": 0, "high": 0}

        for case_data in cases_data:
            try:
                # 解析患者数据 - 创建符合evaluate方法期望的字典
                patient_dict = case_data.get("patient", {})
                patient_data_for_eval = {
                    "nursing_level": patient_dict.get("nursing_level", 3),
                    "adl_score": patient_dict.get("adl_score", 60),
                    "complications_count": patient_dict.get("complications", 0),
                    "stability": patient_dict.get("stability", "stable")
                }

                # 创建PatientData对象用于存储
                patient = PatientData(
                    patient_id=patient_dict.get("patient_id", "unknown"),
                    nursing_level=patient_data_for_eval["nursing_level"],
                    adl_score=patient_data_for_eval["adl_score"],
                    complications_count=patient_data_for_eval["complications_count"],
                    condition_stability=patient_data_for_eval["stability"]
                )

                # 解析机构数据 - 创建符合evaluate方法期望的字典
                institution_dict = case_data.get("institution", {})
                patient_departments = institution_dict.get("department_coverage", [])
                large_hospital_deps = institution_dict.get("large_hospital_departments", patient_departments)
                small_hospital_deps = institution_dict.get("small_hospital_departments", patient_departments)

                institution_data_for_eval = {
                    "bed_availability_rate": institution_dict.get("bed_availability", 30),
                    "equipment_score": institution_dict.get("equipment_score", 3),
                    "nurse_to_bed_ratio": institution_dict.get("nurse_ratio", "1:6"),
                    "target_department": institution_dict.get("target_department", "内科"),
                    "large_hospital_departments": large_hospital_deps,
                    "small_hospital_departments": small_hospital_deps
                }

                # 创建InstitutionData对象用于存储
                institution = InstitutionData(
                    institution_id=institution_dict.get("institution_id", "unknown"),
                    name=institution_dict.get("name", "未知机构"),
                    bed_availability_rate=institution_data_for_eval["bed_availability_rate"],
                    equipment_score=institution_data_for_eval["equipment_score"],
                    nurse_to_bed_ratio=institution_data_for_eval["nurse_to_bed_ratio"],
                    departments=patient_departments,
                    target_department=institution_data_for_eval["target_department"]
                )

                # 创建案例并评估
                case = ReferralCase(
                    case_id=case_data.get("case_id", f"BATCH_{len(results)}"),
                    patient=patient,
                    institution=institution,
                    risk_coefficient=case_data.get("risk_coefficient", "stable_period"),
                    return_visit_history=case_data.get("return_visit_history", 0),
                    transfer_time_minutes=case_data.get("transfer_time_minutes", 60),
                    patient_willingness=case_data.get("patient_willingness", "agree")
                )

                result = engine.evaluate(case, patient_data_for_eval, institution_data_for_eval)

                # 生成 LLM 建议（当评估结果为谨慎下转或暂不适合时）
                if result.risk_level in ["low", "medium", "high"]:
                    try:
                        llm_advice = generate_advice(result)
                        if llm_advice:
                            result.suggestion = llm_advice
                    except Exception:
                        pass

                results.append(result.to_dict())

                # 统计
                risk_level = result.risk_level
                if risk_level in summary:
                    summary[risk_level] += 1

                # 保存到数据库
                try:
                    save_assessment(
                        case_id=result.case_id,
                        total_score=result.total_score,
                        risk_level=result.risk_level,
                        dimension_scores=result.dimension_scores,
                        can_referral=result.can_referral,
                        suggestion=result.suggestion,
                        patient_data=patient.to_dict(),
                        institution_data=institution.to_dict()
                    )
                except Exception:
                    pass

            except Exception as e:
                results.append({"error": str(e), "case_id": case_data.get("case_id", "unknown")})

        return jsonify({
            "results": results,
            "summary": summary
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


def main():
    """主函数"""
    # 确保数据目录存在
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # 初始化数据库
    try:
        init_db()
    except Exception as e:
        print(f"警告：数据库初始化失败: {e}", file=sys.stderr)

    # 启动服务器
    print("启动反向转诊评估 API 服务器...")
    print("API端点：")
    print("  GET /api/health      - 健康检查")
    print("  GET  /api/assessments - 查询历史评估")
    print("  GET  /api/summary     - 获取统计摘要")
    print("  POST /api/assess      - 提交新评估")
    print("  POST /api/batch       - 批量评估")
    print("\nHTML看板：http://localhost:5000")
    print("\n按 Ctrl+C 停止服务器")

    app.run(host="0.0.0.0", port=5000, debug=True)


if __name__ == "__main__":
    main()