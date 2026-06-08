"""
Rich彩色输出模块 - 为CLI命令提供富文本格式化输出

功能：
- 评估结果彩色格式化（Table组件展示各维度得分）
- 进度条显示
- 风险分级颜色（高风险=红色、中风险=黄色、低风险=绿色、适合下转=青色）
- 下转建议自然语言输出（Rich Panel组件）
"""
from typing import Dict, Optional

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.syntax import Syntax
from rich.text import Text


# 中文维度名称映射
DIMENSION_NAMES_CN = {
    "patient_needs": "护理需求",
    "institution_capacity": "机构能力",
    "risk_factors": "风险系数",
    "distance": "距离因素",
    "patient_willingness": "患方意愿",
}

# 风险分级颜色映射
RISK_LEVEL_COLORS = {
    "suitable": "cyan",    # 青色 - 适合下转
    "low": "green",        # 绿色 - 低风险
    "medium": "yellow",    # 黄色 - 中风险
    "high": "red"          # 红色 - 高风险
}

# 风险分级中文名称
RISK_LEVEL_NAMES_CN = {
    "suitable": "适合下转",
    "low": "低风险（谨慎下转）",
    "medium": "中风险",
    "high": "高风险"
}


def get_risk_color(risk_level: str) -> str:
    """获取风险分级的颜色

    Args:
        risk_level: 风险分级 (suitable/low/medium/high)

    Returns:
        Rich颜色名称
    """
    return RISK_LEVEL_COLORS.get(risk_level, "white")


def get_risk_name_cn(risk_level: str) -> str:
    """获取风险分级的中文名称

    Args:
        risk_level: 风险分级

    Returns:
        中文名称
    """
    return RISK_LEVEL_NAMES_CN.get(risk_level, risk_level)


def create_score_bar(score: float, max_score: float = 5.0, width: int = 20) -> str:
    """创建得分条形图

    Args:
        score: 得分
        max_score: 满分
        width: 条形图宽度

    Returns:
        条形图字符串
    """
    filled = int((score / max_score) * width)
    empty = width - filled
    bar = "█" * filled + "░" * empty
    return bar


def format_result_output(result, console: Optional[Console] = None) -> None:
    """格式化输出评估结果

    Args:
        result: EvaluationResult对象
        console: Rich Console对象，如果为None则创建新的
    """
    if console is None:
        console = Console()

    risk_color = get_risk_color(result.risk_level)
    risk_name = get_risk_name_cn(result.risk_level)

    # 创建主面板显示评估结果摘要
    summary_text = f"""[bold]案例ID：[/bold] {result.case_id}
[bold]总分：[/bold] [{risk_color}]{result.total_score}[/{risk_color}] / 25
[bold]风险分级：[/bold] [{risk_color}]{risk_name}[/{risk_color}]
[bold]建议下转：[/bold] {"是 ✓" if result.can_referral else "否 ✗"}"""

    console.print(Panel(
        summary_text,
        title="[bold cyan]反向转诊可行性评估结果[/bold cyan]",
        border_style="cyan",
        padding=(1, 2)
    ))

    # 创建维度得分表格
    table = Table(
        title="[bold]维度得分明细[/bold]",
        show_header=True,
        header_style="bold magenta",
        border_style="dim",
        row_styles=["", "dim"]
    )

    table.add_column("维度", style="cyan", width=15)
    table.add_column("得分", justify="right", width=8)
    table.add_column("权重", justify="right", width=8)
    table.add_column("加权得分", justify="right", width=10)
    table.add_column("得分条形图", width=22)

    # 填充维度数据
    breakdown = result.get_dimension_breakdown()
    for item in breakdown:
        dim_name = item["dimension"]
        dim_name_cn = DIMENSION_NAMES_CN.get(dim_name, dim_name)
        score = item["score"]
        weight = item["weight"]
        weighted = item["weighted_score"]

        # 根据得分确定颜色
        if score >= 4:
            score_color = "green"
        elif score >= 3:
            score_color = "cyan"
        elif score >= 2:
            score_color = "yellow"
        else:
            score_color = "red"

        bar = create_score_bar(score)
        bar_text = Text(f"[{score_color}]{bar}[/{score_color}]")

        table.add_row(
            dim_name_cn,
            f"[{score_color}]{score}[/{score_color}]",
            f"{weight:.2f}",
            f"[bold]{weighted:.2f}[/bold]",
            bar_text
        )

    console.print(table)

    # 创建建议面板
    suggestion_panel = Panel(
        f"[bold cyan]{result.suggestion}[/bold cyan]",
        title="[bold]下转建议[/bold]",
        border_style=risk_color,
        padding=(1, 2)
    )
    console.print(suggestion_panel)

    # 打印分隔线
    console.print()


def create_progress_bar() -> Progress:
    """创建进度条实例

    Returns:
        Rich Progress对象
    """
    return Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(bar_width=40),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        console=Console()
    )


def format_batch_summary(results: list, stats: Dict[str, int], console: Optional[Console] = None) -> None:
    """格式化批量评估汇总输出

    Args:
        results: 评估结果列表
        stats: 统计字典 {suitable, low, medium, high}
        console: Rich Console对象
    """
    if console is None:
        console = Console()

    total = len(results)
    if total == 0:
        console.print("[yellow]没有评估结果[/yellow]")
        return

    # 汇总统计表格
    table = Table(
        title="[bold cyan]批量评估汇总统计[/bold cyan]",
        show_header=False,
        border_style="cyan"
    )

    table.add_column("指标", style="cyan")
    table.add_column("数值", justify="right", style="green")

    table.add_row("总记录数", str(total))
    table.add_row("适合下转", f"[cyan]{stats.get('suitable', 0)}[/{cyan}]")
    table.add_row("低风险（谨慎下转）", f"[green]{stats.get('low', 0)}[/{green}]")
    table.add_row("中风险", f"[yellow]{stats.get('medium', 0)}[/{yellow}]")
    table.add_row("高风险", f"[red]{stats.get('high', 0)}[/{red}]")

    console.print(table)


def format_history_table(records: list, console: Optional[Console] = None) -> None:
    """格式化历史记录表格输出

    Args:
        records: 历史记录列表
        console: Rich Console对象
    """
    if console is None:
        console = Console()

    if not records:
        console.print("[yellow]没有找到符合条件的历史记录[/yellow]")
        return

    table = Table(
        title=f"[bold cyan]历史评估记录（共 {len(records)} 条）[/bold cyan]",
        show_header=True,
        header_style="bold magenta",
        border_style="dim"
    )

    table.add_column("案例ID", style="cyan")
    table.add_column("总分", justify="right")
    table.add_column("风险分级", justify="center")
    table.add_column("建议下转", justify="center")
    table.add_column("评估时间")

    for record in records:
        risk_level = record.get("risk_level", "")
        risk_color = get_risk_color(risk_level)
        risk_name = get_risk_name_cn(risk_level)

        table.add_row(
            record.get("case_id", ""),
            f"[{risk_color}]{record.get('total_score', '')}[/{risk_color}]",
            f"[{risk_color}]{risk_name}[/{risk_color}]",
            "是" if record.get("can_referral") else "否",
            record.get("created_at", "")
        )

    console.print(table)


if __name__ == "__main__":
    # 测试输出格式
    console = Console()

    # 模拟数据测试
    class MockResult:
        def __init__(self):
            self.case_id = "TEST_001"
            self.total_score = 16.5
            self.risk_level = "suitable"
            self.can_referral = True
            self.suggestion = "评估结果显示该患者适合下转至下级医院继续康复治疗。需要重点关注：护理需求。"
            self.dimension_scores = {
                "patient_needs": 3.5,
                "institution_capacity": 4.0,
                "risk_factors": 3.0,
                "distance": 4.5,
                "patient_willingness": 5.0
            }
            self.dimension_weights = {
                "patient_needs": 0.25,
                "institution_capacity": 0.20,
                "risk_factors": 0.20,
                "distance": 0.15,
                "patient_willingness": 0.20
            }

        def get_dimension_breakdown(self):
            breakdown = []
            for dim_name, score in self.dimension_scores.items():
                weight = self.dimension_weights.get(dim_name, 1.0)
                breakdown.append({
                    "dimension": dim_name,
                    "score": score,
                    "weight": weight,
                    "weighted_score": score * weight
                })
            return breakdown

    console.print("[bold]测试Rich彩色输出[/bold]\n")
    format_result_output(MockResult(), console)
