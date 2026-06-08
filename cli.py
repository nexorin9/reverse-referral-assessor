"""
反向转诊可行性评估工具 - CLI 入口
使用 Click 框架实现命令行接口

子命令：
- eval：评估单个患者
- batch：批量评估
- config：查看/修改权重配置
- report：生成历史评估报告
"""
import sys
import json
import csv
from pathlib import Path
from typing import Optional

import click
from rich.console import Console

# 处理相对导入和绝对导入
if __name__ == "__main__" or not __package__:
    from models.case import ReferralCase
    from models.patient import PatientData
    from models.institution import InstitutionData
    from models.result import EvaluationResult
    from config_loader import ConfigLoader, load_config, Config, DimensionWeights
    from scoring_engine import ScoringEngine
    from cli.rich_output import format_result_output, format_batch_summary
    from llm_advisor import generate_advice
else:
    from .models.case import ReferralCase
    from .models.patient import PatientData
    from .models.institution import InstitutionData
    from .models.result import EvaluationResult
    from .config_loader import ConfigLoader, load_config, Config, DimensionWeights
    from .scoring_engine import ScoringEngine
    from .cli.rich_output import format_result_output, format_batch_summary
    from .llm_advisor import generate_advice


console = Console()


@click.group()
@click.version_option(version="1.0.0")
def referral_assess():
    """反向转诊可行性评估工具

    输入患者病情、护理需求、下级医院设备能力，
    输出是否适合下转的风险评分和下转建议。
    """
    pass


@referral_assess.command()
@click.option(
    "--patient-data",
    "-p",
    required=True,
    type=str,
    help="患者数据JSON字符串，格式：{\"nursing_level\":3,\"adl_score\":50,\"complications_count\":1,\"stability\":\"stable\"}"
)
@click.option(
    "--institution-data",
    "-i",
    required=True,
    type=str,
    help="机构数据JSON字符串，格式：{\"bed_availability_rate\":30,\"equipment_score\":3,\"nurse_to_bed_ratio\":\"1:6\",\"target_department\":\"内科\",\"large_hospital_departments\":[\"内科\",\"外科\"],\"small_hospital_departments\":[\"内科\"]}"
)
@click.option(
    "--case-id",
    "-c",
    default=None,
    type=str,
    help="案例ID（可选，默认自动生成）"
)
@click.option(
    "--risk-coefficient",
    "-r",
    default="observation_period",
    type=click.Choice(["stable_period", "observation_period", "acute"]),
    help="病情紧急度：stable_period=稳定期, observation_period=观察期, acute=急症"
)
@click.option(
    "--return-visit-history",
    "-v",
    default=0,
    type=int,
    help="既往返诊记录次数"
)
@click.option(
    "--transfer-time-minutes",
    "-t",
    default=60,
    type=int,
    help="转诊耗时（分钟）"
)
@click.option(
    "--patient-willingness",
    "-w",
    default="agree",
    type=click.Choice(["agree", "hesitant", "refuse"]),
    help="患方意愿：agree=同意, hesitant=犹豫, refuse=拒绝"
)
@click.option(
    "--config",
    "-C",
    type=str,
    default=None,
    help="配置文件路径（可选）"
)
@click.option(
    "--output",
    "-o",
    type=str,
    default=None,
    help="输出文件路径（可选，JSON格式）"
)
def eval(
    patient_data: str,
    institution_data: str,
    case_id: Optional[str],
    risk_coefficient: str,
    return_visit_history: int,
    transfer_time_minutes: int,
    patient_willingness: str,
    config: Optional[str],
    output: Optional[str]
):
    """评估单个患者的下转可行性

    示例：
        referral-assess eval -p '{"nursing_level":3}' -i '{"bed_availability_rate":30}'
    """
    try:
        # 解析患者数据
        try:
            patient_dict = json.loads(patient_data)
        except json.JSONDecodeError as e:
            console.print(f"[red]错误：患者数据JSON格式无效：{e}[/red]")
            sys.exit(1)

        # 解析机构数据
        try:
            institution_dict = json.loads(institution_data)
        except json.JSONDecodeError as e:
            console.print(f"[red]错误：机构数据JSON格式无效：{e}[/red]")
            sys.exit(1)

        # 构建患者数据对象
        patient = PatientData(
            patient_id=patient_dict.get("patient_id", case_id or "UNKNOWN"),
            nursing_level=patient_dict.get("nursing_level", 3),
            adl_score=patient_dict.get("adl_score", 50),
            complications_count=patient_dict.get("complications_count", 0),
            condition_stability=patient_dict.get("condition_stability", patient_dict.get("stability", "relatively_stable"))
        )

        # 构建机构数据对象
        # InstitutionData 模型字段：institution_id, name, bed_availability_rate, equipment_score,
        # nurse_to_bed_ratio, departments, target_department
        institution = InstitutionData(
            institution_id=institution_dict.get("institution_id", "INST_DEFAULT"),
            name=institution_dict.get("name", "默认机构"),
            bed_availability_rate=institution_dict.get("bed_availability_rate", 20),
            equipment_score=institution_dict.get("equipment_score", 3),
            nurse_to_bed_ratio=institution_dict.get("nurse_to_bed_ratio", "1:8"),
            departments=institution_dict.get("departments", institution_dict.get("small_hospital_departments", [])),
            target_department=institution_dict.get("target_department", "内科")
        )

        # 生成案例ID
        if case_id is None:
            case_id = f"CASE_{patient.nursing_level}_{institution.bed_availability_rate}"

        # 构建转诊案例
        case = ReferralCase(
            case_id=case_id,
            patient=patient,
            institution=institution,
            risk_coefficient=risk_coefficient,
            return_visit_history=return_visit_history,
            transfer_time_minutes=transfer_time_minutes,
            patient_willingness=patient_willingness
        )

        # 加载配置并创建评分引擎
        config_loader = ConfigLoader(config)
        config_obj = config_loader.load()
        engine = ScoringEngine(config_obj)

        # 执行评估
        result = engine.evaluate(
            case=case,
            patient_data={
                "nursing_level": patient.nursing_level,
                "adl_score": patient.adl_score,
                "complications_count": patient.complications_count,
                "stability": patient.condition_stability
            },
            institution_data={
                "bed_availability_rate": institution.bed_availability_rate,
                "equipment_score": institution.equipment_score,
                "nurse_to_bed_ratio": institution.nurse_to_bed_ratio,
                "target_department": institution.target_department,
                "large_hospital_departments": institution_dict.get("large_hospital_departments", []),
                "small_hospital_departments": institution_dict.get("small_hospital_departments", institution.departments)
            }
        )

        # 输出结果
        if output:
            # JSON输出到文件
            output_data = {
                "case_id": result.case_id,
                "total_score": result.total_score,
                "risk_level": result.risk_level,
                "can_referral": result.can_referral,
                "suggestion": result.suggestion,
                "dimension_scores": result.dimension_scores
            }
            with open(output, "w", encoding="utf-8") as f:
                json.dump(output_data, f, ensure_ascii=False, indent=2)
            console.print(f"[green]结果已保存到：{output}[/green]")
        else:
            # 使用Rich彩色输出格式化评估结果
            format_result_output(result, console)

            # 生成 LLM 建议（当评估结果为谨慎下转或暂不适合时）
            if result.risk_level in ["low", "medium", "high"]:
                try:
                    llm_advice = generate_advice(result)
                    if llm_advice:
                        from rich.panel import Panel
                        from rich.text import Text

                        risk_color = "yellow" if result.risk_level == "low" else "red"
                        advice_panel = Panel(
                            Text(llm_advice, style="cyan"),
                            title="[bold]LLM 智能建议[/bold]",
                            border_style=risk_color,
                            padding=(1, 2)
                        )
                        console.print(advice_panel)
                except Exception as e:
                    # LLM 建议生成失败不影响主流程
                    pass

    except Exception as e:
        console.print(f"[red]评估失败：{e}[/red]")
        sys.exit(1)


@referral_assess.command()
@click.option(
    "--input",
    "-i",
    required=True,
    type=click.Path(exists=True),
    help="输入CSV文件路径（包含患者和机构数据）"
)
@click.option(
    "--output",
    "-o",
    type=str,
    default=None,
    help="输出CSV文件路径（评估结果，可选）"
)
@click.option(
    "--config",
    "-C",
    type=str,
    default=None,
    help="配置文件路径（可选）"
)
def batch(
    input: str,
    output: Optional[str],
    config: Optional[str]
):
    """批量评估患者下转可行性

    CSV文件格式：
        nursing_level,adl_score,complications_count,stability,bed_availability_rate,equipment_score,nurse_to_bed_ratio,target_department,risk_coefficient,return_visit_history,transfer_time_minutes,patient_willingness

    示例：
        referral-assess batch -i data/patients_sample.csv -o results.csv
    """
    try:
        # 读取CSV文件
        with open(input, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        if not rows:
            console.print("[yellow]警告：CSV文件为空[/yellow]")
            sys.exit(0)

        console.print(f"[cyan]开始批量评估，共 {len(rows)} 条记录...[/cyan]")

        # 加载配置
        config_loader = ConfigLoader(config)
        config_obj = config_loader.load()
        engine = ScoringEngine(config_obj)

        # 批量评估结果
        results = []
        stats = {"suitable": 0, "low": 0, "medium": 0, "high": 0}

        for idx, row in enumerate(rows, 1):
            try:
                #解析行数据
                patient_dict = {
                    "patient_id": row.get("patient_id", row.get("case_id", f"BATCH_{idx}")),
                    "nursing_level": int(row.get("nursing_level", 3)),
                    "adl_score": int(row.get("adl_score", 50)),
                    "complications_count": int(row.get("complications_count", 0)),
                    "condition_stability": row.get("condition_stability", row.get("stability", "relatively_stable"))
                }

                institution_dict = {
                    "institution_id": row.get("institution_id", f"INST_{idx}"),
                    "name": row.get("name", f"机构_{idx}"),
                    "bed_availability_rate": float(row.get("bed_availability_rate", 20)),
                    "equipment_score": float(row.get("equipment_score", 3)),
                    "nurse_to_bed_ratio": row.get("nurse_to_bed_ratio", "1:8"),
                    "departments": row.get("departments", "").split(";") if row.get("departments") else row.get("small_hospital_departments", "").split(";") if row.get("small_hospital_departments") else [],
                    "target_department": row.get("target_department", "内科"),
                    "large_hospital_departments": row.get("large_hospital_departments", "").split(";") if row.get("large_hospital_departments") else [],
                    "small_hospital_departments": row.get("small_hospital_departments", "").split(";") if row.get("small_hospital_departments") else []
                }

                case_id = row.get("case_id", f"BATCH_{idx}")

                patient = PatientData(**patient_dict)
                # InstitutionData 需要 institution_id, name, departments 等字段
                institution = InstitutionData(
                    institution_id=institution_dict["institution_id"],
                    name=institution_dict["name"],
                    bed_availability_rate=institution_dict["bed_availability_rate"],
                    equipment_score=int(institution_dict["equipment_score"]),
                    nurse_to_bed_ratio=institution_dict["nurse_to_bed_ratio"],
                    departments=institution_dict["departments"],
                    target_department=institution_dict["target_department"]
                )

                case = ReferralCase(
                    case_id=case_id,
                    patient=patient,
                    institution=institution,
                    risk_coefficient=row.get("risk_coefficient", "observation_period"),
                    return_visit_history=int(row.get("return_visit_history", 0)),
                    transfer_time_minutes=int(row.get("transfer_time_minutes", 60)),
                    patient_willingness=row.get("patient_willingness", "agree")
                )

                result = engine.evaluate(
                    case=case,
                    patient_data=patient_dict,
                    institution_data=institution_dict
                )

                results.append(result)
                stats[result.risk_level] = stats.get(result.risk_level, 0) + 1

                console.print(f"[green]✓[/green] {case_id}: 总分={result.total_score}, 分级={result.risk_level}")

            except Exception as e:
                console.print(f"[red]✗[/red] 第{idx}条记录评估失败：{e}")
                continue

        # 输出汇总统计
        console.print("\n[bold cyan]批量评估汇总统计[/bold cyan]")
        console.print(f"总记录数：{len(results)}")
        console.print(f"适合下转：{stats['suitable']}")
        console.print(f"低风险（谨慎下转）：{stats['low']}")
        console.print(f"中风险：{stats['medium']}")
        console.print(f"高风险：{stats['high']}")

        # 保存结果到CSV
        if output:
            with open(output, "w", encoding="utf-8", newline="") as f:
                fieldnames = ["case_id", "total_score", "risk_level", "can_referral", "suggestion",
                              "patient_needs", "institution_capacity", "risk_factors", "distance", "patient_willingness"]
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()

                for result in results:
                    row_data = {
                        "case_id": result.case_id,
                        "total_score": result.total_score,
                        "risk_level": result.risk_level,
                        "can_referral": result.can_referral,
                        "suggestion": result.suggestion
                    }
                    row_data.update(result.dimension_scores)
                    writer.writerow(row_data)

            console.print(f"[green]结果已保存到：{output}[/green]")

    except FileNotFoundError:
        console.print(f"[red]错误：文件不存在：{input}[/red]")
        sys.exit(1)
    except Exception as e:
        console.print(f"[red]批量评估失败：{e}[/red]")
        sys.exit(1)


@referral_assess.group()
@click.option(
    "--config",
    "-C",
    type=str,
    default=None,
    help="配置文件路径（可选）"
)
@click.pass_context
def config(ctx, config):
    """配置管理命令：查看、修改、重置权重配置

    子命令：
    - show：显示当前配置
    - set：修改特定权重
    - reset：重置为默认配置
    """
    ctx.ensure_object(dict)
    ctx.obj['config_path'] = config


@config.command("show")
@click.pass_context
def config_show(ctx):
    """显示当前权重配置

    示例：
        referral-assess config show
    """
    try:
        config_loader = ConfigLoader(ctx.obj.get('config_path'))
        config_obj = config_loader.load()

        console.print("\n[bold cyan]当前权重配置[/bold cyan]")
        console.print(f"配置文件：{ctx.obj.get('config_path') or '默认config.yaml'}")

        weights = config_obj.weights
        console.print("\n[bold]主维度权重[/bold]")
        console.print(f"  护理需求权重（patient_needs）：{weights.patient_needs}")
        console.print(f"  机构能力权重（institution_capacity）：{weights.institution_capacity}")
        console.print(f"  风险系数权重（risk_factors）：{weights.risk_factors}")
        console.print(f"  距离因素权重（distance）：{weights.distance}")
        console.print(f"  患方意愿权重（patient_willingness）：{weights.patient_willingness}")

        total = weights.patient_needs + weights.institution_capacity + weights.risk_factors + weights.distance + weights.patient_willingness
        weight_ok = abs(total - 1.0) < 0.001
        console.print(f"  权重之和：{total:.4f} [{'✓ 通过' if weight_ok else '✗ 错误'}]")

        thresholds = config_obj.thresholds
        console.print("\n[bold]风险分级阈值[/bold]")
        console.print(f"  适合下转阈值（≥）：{thresholds.suitable}")
        console.print(f"  谨慎下转阈值（≥）：{thresholds.cautious}")

        patient_weights = config_obj.patient_weights
        console.print("\n[bold]护理需求子维度权重[/bold]")
        console.print(f"  护理等级权重：{patient_weights.nursing_level}")
        console.print(f"  ADL评分权重：{patient_weights.adl_score}")
        console.print(f"  并发症数权重：{patient_weights.complications}")
        console.print(f"  病情稳定度权重：{patient_weights.stability}")

        institution_weights = config_obj.institution_weights
        console.print("\n[bold]机构能力子维度权重[/bold]")
        console.print(f"  空床率权重：{institution_weights.bed_availability}")
        console.print(f"  设备能力权重：{institution_weights.equipment}")
        console.print(f"  护理配比权重：{institution_weights.nurse_ratio}")
        console.print(f"  科室覆盖权重：{institution_weights.department_coverage}")

        risk_weights = config_obj.risk_weights
        console.print("\n[bold]风险系数子维度权重[/bold]")
        console.print(f"  病情紧急度权重：{risk_weights.urgency}")
        console.print(f"  既往返诊记录权重：{risk_weights.readmission_history}")

        distance_weights = config_obj.distance_weights
        console.print("\n[bold]距离因素子维度权重[/bold]")
        console.print(f"  转诊耗时权重：{distance_weights.travel_time}")
        console.print(f"  患方意愿权重：{distance_weights.patient_willingness}")
        console.print(f"  总距离因素权重：{distance_weights.distance_overall}")

    except Exception as e:
        console.print(f"[red]读取配置失败：{e}[/red]")
        sys.exit(1)


@config.command("set")
@click.argument("dimension")
@click.argument("value", type=float)
@click.pass_context
def config_set(ctx, dimension, value):
    """修改特定维度的权重值（临时修改，仅影响本次运行）

    可用维度：
    - patient_needs：护理需求权重
    - institution_capacity：机构能力权重
    - risk_factors：风险系数权重
    - distance：距离因素权重
    - patient_willingness：患方意愿权重

    示例：
        referral-assess config set patient_needs 0.30
        referral-assess config set risk_factors 0.25
    """
    valid_dimensions = [
        "patient_needs", "institution_capacity", "risk_factors",
        "distance", "patient_willingness"
    ]

    if dimension not in valid_dimensions:
        console.print(f"[red]错误：不支持的维度 '{dimension}'[/red]")
        console.print(f"支持的维度：{', '.join(valid_dimensions)}")
        sys.exit(1)

    if value < 0 or value > 1:
        console.print(f"[red]错误：权重值必须在 0-1 之间[/red]")
        sys.exit(1)

    try:
        config_loader = ConfigLoader(ctx.obj.get('config_path'))
        config_obj = config_loader.load()

        old_value = getattr(config_obj.weights, dimension)
        config_loader.override_weight(dimension, value)
        new_value = getattr(config_obj.weights, dimension)

        console.print(f"[green]已修改权重：{dimension}[/green]")
        console.print(f"  旧值：{old_value}")
        console.print(f"  新值：{new_value}")

        # 验证权重和（基于内存中的当前配置，不重新加载）
        total = (
            config_obj.weights.patient_needs +
            config_obj.weights.institution_capacity +
            config_obj.weights.risk_factors +
            config_obj.weights.distance +
            config_obj.weights.patient_willingness
        )
        if abs(total - 1.0) < 0.001:
            console.print(f"[green]权重验证通过（总和=1.0）[/green]")
        else:
            console.print(f"[yellow]警告：权重之和={total:.4f}，可能影响评估准确性[/yellow]")

        console.print("\n[dim]注意：此为临时修改，仅影响本次运行[/dim]")
        console.print("[dim]如需永久修改，请直接编辑 config.yaml 文件[/dim]")

    except Exception as e:
        console.print(f"[red]修改配置失败：{e}[/red]")
        sys.exit(1)


@config.command("reset")
@click.pass_context
def config_reset(ctx):
    """重置为 config.yaml 默认配置

    示例：
        referral-assess config reset
    """
    try:
        config_loader = ConfigLoader(ctx.obj.get('config_path'))
        config_loader.reset_to_defaults()
        config_obj = config_loader.load()

        console.print("[green]配置已重置为默认值[/green]")
        console.print(f"配置文件：{ctx.obj.get('config_path') or '默认config.yaml'}")

        weights = config_obj.weights
        console.print("\n[bold]当前主维度权重[/bold]")
        console.print(f"  护理需求权重：{weights.patient_needs}")
        console.print(f"  机构能力权重：{weights.institution_capacity}")
        console.print(f"  风险系数权重：{weights.risk_factors}")
        console.print(f"  距离因素权重：{weights.distance}")
        console.print(f"  患方意愿权重：{weights.patient_willingness}")

        total = weights.patient_needs + weights.institution_capacity + weights.risk_factors + weights.distance + weights.patient_willingness
        console.print(f"  权重之和：{total:.4f}")

    except Exception as e:
        console.print(f"[red]重置配置失败：{e}[/red]")
        sys.exit(1)


@referral_assess.command()
@click.option(
    "--start-date",
    "-s",
    type=str,
    default=None,
    help="起始日期（YYYY-MM-DD格式）"
)
@click.option(
    "--end-date",
    "-e",
    type=str,
    default=None,
    help="结束日期（YYYY-MM-DD格式）"
)
@click.option(
    "--risk-level",
    "-r",
    type=click.Choice(["suitable", "low", "medium", "high", "all"]),
    default="all",
    help="风险分级过滤"
)
@click.option(
    "--patient-id",
    "-p",
    type=str,
    default=None,
    help="患者ID精确查询"
)
@click.option(
    "--limit",
    "-l",
    type=int,
    default=20,
    help="返回记录数量限制"
)
@click.option(
    "--config",
    "-C",
    type=str,
    default=None,
    help="配置文件路径（可选）"
)
def report(
    start_date: Optional[str],
    end_date: Optional[str],
    risk_level: str,
    patient_id: Optional[str],
    limit: int,
    config: Optional[str]
):
    """查询历史评估记录

    示例：
        referral-assess report -r suitable -l 10
        referral-assess report -s 2024-01-01 -e 2024-12-31
    """
    try:
        # 尝试导入数据库模块（如果存在）
        try:
            from db import get_history
        except ImportError:
            console.print("[yellow]警告：数据库模块未实现，report命令暂时不可用[/yellow]")
            console.print("[dim]请先完成 Task 12: 实现数据存储（SQLite）[/dim]")
            sys.exit(0)

        # 查询历史记录
        filters = {}
        if start_date:
            filters["from_date"] = start_date
        if end_date:
            filters["to_date"] = end_date
        if risk_level and risk_level != "all":
            filters["risk_level"] = risk_level
        if patient_id:
            filters["case_id"] = patient_id

        history, _ = get_history(**filters, limit=limit)

        if not history:
            console.print("[yellow]没有找到符合条件的历史记录[/yellow]")
            return

        console.print(f"\n[bold cyan]历史评估记录（共 {len(history)} 条）[/bold cyan]")

        #表格输出
        from rich.table import Table
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("案例ID", style="cyan")
        table.add_column("总分", justify="right")
        table.add_column("风险分级", justify="center")
        table.add_column("建议下转", justify="center")
        table.add_column("评估时间")

        for record in history:
            table.add_row(
                record.get("case_id", ""),
                str(record.get("total_score", "")),
                record.get("risk_level", ""),
                "是" if record.get("can_referral") else "否",
                record.get("created_at", "")
            )

        console.print(table)

    except Exception as e:
        console.print(f"[red]查询历史记录失败：{e}[/red]")
        sys.exit(1)


def main():
    """CLI入口函数"""
    referral_assess()


if __name__ == "__main__":
    main()