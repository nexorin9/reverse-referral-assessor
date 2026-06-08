"""评估结果数据模型"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class EvaluationResult:
    """评估结果模型

    Attributes:
        case_id: 关联的案例ID
        total_score: 总分 (0-25, 各维度加权求和)
        risk_level: 风险分级
            "high"=高风险, "medium"=中风险, "low"=低风险, "suitable"=适合下转
        dimension_scores: 各维度得分明细
        can_referral: 是否建议下转
        suggestion: 下转建议（自然语言）
        dimension_weights: 用于计算的权重配置
    """
    case_id: str
    total_score: float
    risk_level: str  # "high", "medium", "low", "suitable"
    dimension_scores: Dict[str, float] = field(default_factory=dict)
    can_referral: bool = False
    suggestion: str = ""
    dimension_weights: Optional[Dict[str, float]] = None

    def __post_init__(self):
        """数据验证"""
        valid_levels = ["high", "medium", "low", "suitable"]
        if self.risk_level not in valid_levels:
            raise ValueError(f"风险分级必须是 {valid_levels} 之一")
        if self.total_score < 0 or self.total_score > 25:
            raise ValueError(f"总分必须在0-25之间，实际值: {self.total_score}")

    def get_dimension_breakdown(self) -> List[Dict[str, any]]:
        """获取维度得分明细列表（用于展示）

        Returns:
            List[Dict]:包含维度名称、得分、权重的字典列表
        """
        breakdown = []
        for dim_name, score in self.dimension_scores.items():
            weight = 1.0
            if self.dimension_weights and dim_name in self.dimension_weights:
                weight = self.dimension_weights[dim_name]
            breakdown.append({
                "dimension": dim_name,
                "score": score,
                "weight": weight,
                "weighted_score": score * weight
            })
        return breakdown

    def to_dict(self) -> Dict:
        """转换为字典格式（用于存储）"""
        return {
            "case_id": self.case_id,
            "total_score": self.total_score,
            "risk_level": self.risk_level,
            "can_referral": self.can_referral,
            "suggestion": self.suggestion,
            "dimension_scores": self.dimension_scores
        }