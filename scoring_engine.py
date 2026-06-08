"""
加权评分引擎 - 整合五个维度的评分，计算总分和风险分级

总分阈值：
- ≥15 = 适合下转
- 10-14 = 谨慎下转
- <10 = 暂不适合

风险分级：
- total_score >= 15 → "suitable" (适合下转)
- 10 <= total_score < 15 → "low" (低风险，可考虑下转但需关注)
- 5 <= total_score < 10 → "medium" (中风险，需谨慎评估)
- total_score < 5 → "high" (高风险，不建议下转)
"""

import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

# 处理相对导入和绝对导入
if __name__ == "__main__" or not __package__:
    # 直接运行脚本时使用绝对导入
    from models.case import ReferralCase
    from models.result import EvaluationResult
    from config_loader import Config, DimensionWeights
    from evaluation.patient_evaluator import PatientEvaluator, evaluate_patient_needs
    from evaluation.institution_evaluator import InstitutionEvaluator, evaluate_institution
    from evaluation.risk_evaluator import RiskEvaluator, evaluate_risk_factors
else:
    # 作为包导入时使用相对导入
    from .models.case import ReferralCase
    from .models.result import EvaluationResult
    from .config_loader import Config, DimensionWeights
    from .evaluation.patient_evaluator import PatientEvaluator, evaluate_patient_needs
    from .evaluation.institution_evaluator import InstitutionEvaluator, evaluate_institution
    from .evaluation.risk_evaluator import RiskEvaluator, evaluate_risk_factors


@dataclass
class DimensionScore:
    """单个维度得分"""
    name: str
    weight: float  # 权重
    raw_score: float = 0.0  # 原始得分（归一化到1-5分制的加权分数）
    max_score: float = 5.0  # 该维度满分
    sub_scores: Dict[str, float] = field(default_factory=dict)  # 子维度得分


class ScoringEngine:
    """加权评分引擎"""

    def __init__(self, config: Optional[Config] = None):
        """初始化评分引擎

        Args:
            config: 配置对象，如果为None则使用默认配置
        """
        self.config = config or Config()
        self.patient_evaluator = PatientEvaluator()
        self.institution_evaluator = InstitutionEvaluator()
        self.risk_evaluator = RiskEvaluator()

    def _validate_weights(self) -> bool:
        """验证主维度权重之和是否等于1"""
        weights = self.config.weights
        total = (
            weights.patient_needs +
            weights.institution_capacity +
            weights.risk_factors +
            weights.distance +
            weights.patient_willingness
        )
        return abs(total - 1.0) < 0.001

    def _normalize_weight(self, weight: float) -> float:
        """归一化权重到0-1范围"""
        return max(0.0, min(1.0, weight))

    def _calculate_risk_level(self, total_score: float) -> Tuple[str, bool]:
        """根据总分计算风险分级和是否建议下转

        Args:
            total_score: 总分 (0-25)

        Returns:
            Tuple[str, bool]: (风险分级, 是否建议下转)
        """
        thresholds = self.config.thresholds

        if total_score >= thresholds.suitable:
            # ≥15: 适合下转
            return "suitable", True
        elif total_score >= thresholds.cautious:
            # 10-14: 谨慎下转（低风险）
            return "low", False
        elif total_score >= 5:
            # 5-9: 中风险
            return "medium", False
        else:
            # <5: 高风险
            return "high", False

    def _generate_suggestion(self, risk_level: str, total_score: float, dimension_scores: Dict[str, float]) -> str:
        """生成下转建议

        Args:
            risk_level: 风险分级
            total_score: 总分
            dimension_scores: 各维度得分

        Returns:
            str: 自然语言建议
        """
        if risk_level == "suitable":
            suggestion = "评估结果显示该患者适合下转至下级医院继续康复治疗。"
        elif risk_level == "low":
            suggestion = "评估结果显示该患者可考虑下转，但需密切关注病情变化。"
        elif risk_level == "medium":
            suggestion = "评估结果显示该患者下转存在一定风险，建议在病情进一步稳定后再评估。"
        else:
            suggestion = "评估结果显示该患者目前不适合下转，建议继续在上级医院治疗。"

        # 添加维度分析
        low_dimensions = []
        for dim_name, score in dimension_scores.items():
            if score < 3:
                low_dimensions.append(dim_name)

        if low_dimensions:
            suggestion += f" 需要重点关注：{', '.join(low_dimensions)}。"

        return suggestion

    def evaluate(
        self,
        case: ReferralCase,
        patient_data: Dict,
        institution_data: Dict
    ) -> EvaluationResult:
        """完整评估转诊案例

        Args:
            case: 转诊案例数据
            patient_data: 患者数据字典（包含 nursing_level, adl_score, complications_count, stability）
            institution_data: 机构数据字典（包含 bed_availability_rate, equipment_score, nurse_to_bed_ratio, target_department, large_hospital_departments, small_hospital_departments）

        Returns:
            EvaluationResult: 评估结果
        """
        # 验证权重
        if not self._validate_weights():
            raise ValueError("权重配置无效：主维度权重之和必须等于1")

        # 评估各维度
        # 1. 护理需求评估
        patient_result = self.patient_evaluator.evaluate(
            nursing_level=patient_data.get('nursing_level', 3),
            adl_score=patient_data.get('adl_score', 50),
            complications_count=patient_data.get('complications_count', 0),
            stability=patient_data.get('stability', 'relatively_stable')
        )

        # 2. 机构能力评估
        institution_result = self.institution_evaluator.evaluate(
            bed_availability_rate=institution_data.get('bed_availability_rate', 10),
            equipment_score=institution_data.get('equipment_score', 3),
            nurse_to_bed_ratio=institution_data.get('nurse_to_bed_ratio', '1:8'),
            target_department=institution_data.get('target_department', '内科'),
            large_hospital_departments=institution_data.get('large_hospital_departments', []),
            small_hospital_departments=institution_data.get('small_hospital_departments', [])
        )

        # 3. 风险因素评估（包含病情紧急度和既往返诊记录）
        risk_result = self.risk_evaluator.evaluate(
            urgency=case.risk_coefficient,
            referral_history=case.return_visit_history,
            distance_minutes=case.transfer_time_minutes,
            willingness=case.patient_willingness
        )

        # 计算加权总分
        # 各维度得分 × 权重
        weights = self.config.weights

        patient_score = patient_result.total_score  # 1-5
        institution_score = institution_result.total_score  # 1-5
        risk_score = risk_result.urgency_score * self.config.risk_weights.urgency + \
                     risk_result.referral_history_score * self.config.risk_weights.readmission_history  # 1-5
        distance_score = risk_result.distance_time_score  # 1-5
        willingness_score = risk_result.willingness_score  # 1-5

        # 加权求和
        total_score = (
            patient_score * weights.patient_needs +
            institution_score * weights.institution_capacity +
            risk_score * weights.risk_factors +
            distance_score * weights.distance +
            willingness_score * weights.patient_willingness
        )

        # 归一化到0-25分制（乘以5）
        # 由于每个维度最大5分，权重和为1，所以 total_score 实际范围是 1-5
        # 为了匹配阈值（15, 10），需要乘以5
        normalized_score = total_score * 5.0

        # 计算风险分级
        risk_level, can_referral = self._calculate_risk_level(normalized_score)

        # 生成建议
        suggestion = self._generate_suggestion(
            risk_level,
            normalized_score,
            {
                'patient_needs': patient_score,
                'institution_capacity': institution_score,
                'risk_factors': risk_score,
                'distance': distance_score,
                'patient_willingness': willingness_score
            }
        )

        # 构建维度得分明细
        dimension_scores = {
            'patient_needs': round(patient_score, 2),
            'institution_capacity': round(institution_score, 2),
            'risk_factors': round(risk_score, 2),
            'distance': round(distance_score, 2),
            'patient_willingness': round(willingness_score, 2)
        }

        # 构建权重字典
        dimension_weights_dict = {
            'patient_needs': weights.patient_needs,
            'institution_capacity': weights.institution_capacity,
            'risk_factors': weights.risk_factors,
            'distance': weights.distance,
            'patient_willingness': weights.patient_willingness
        }

        return EvaluationResult(
            case_id=case.case_id,
            total_score=round(normalized_score, 2),
            risk_level=risk_level,
            dimension_scores=dimension_scores,
            can_referral=can_referral,
            suggestion=suggestion,
            dimension_weights=dimension_weights_dict
        )

    def evaluate_simple(
        self,
        patient_score: float,
        institution_score: float,
        risk_score: float,
        distance_score: float,
        willingness_score: float
    ) -> EvaluationResult:
        """简化评估接口（直接使用各维度评分）

        Args:
            patient_score: 护理需求评分 (1-5)
            institution_score: 机构能力评分 (1-5)
            risk_score: 风险系数评分 (1-5)
            distance_score: 距离因素评分 (1-5)
            willingness_score: 患方意愿评分 (1-5)

        Returns:
            EvaluationResult: 评估结果
        """
        # 验证权重
        if not self._validate_weights():
            raise ValueError("权重配置无效：主维度权重之和必须等于1")

        weights = self.config.weights

        # 加权求和
        total_score = (
            patient_score * weights.patient_needs +
            institution_score * weights.risk_factors +
            risk_score * weights.risk_factors +
            distance_score * weights.distance +
            willingness_score * weights.patient_willingness
        )

        # 归一化到0-25分制
        normalized_score = total_score * 5.0

        # 计算风险分级
        risk_level, can_referral = self._calculate_risk_level(normalized_score)

        # 生成建议
        suggestion = self._generate_suggestion(
            risk_level,
            normalized_score,
            {
                'patient_needs': patient_score,
                'institution_capacity': institution_score,
                'risk_factors': risk_score,
                'distance': distance_score,
                'patient_willingness': willingness_score
            }
        )

        dimension_scores = {
            'patient_needs': round(patient_score, 2),
            'institution_capacity': round(institution_score, 2),
            'risk_factors': round(risk_score, 2),
            'distance': round(distance_score, 2),
            'patient_willingness': round(willingness_score, 2)
        }

        dimension_weights_dict = {
            'patient_needs': weights.patient_needs,
            'institution_capacity': weights.institution_capacity,
            'risk_factors': weights.risk_factors,
            'distance': weights.distance,
            'patient_willingness': weights.patient_willingness
        }

        return EvaluationResult(
            case_id="quick评估",
            total_score=round(normalized_score, 2),
            risk_level=risk_level,
            dimension_scores=dimension_scores,
            can_referral=can_referral,
            suggestion=suggestion,
            dimension_weights=dimension_weights_dict
        )

    def get_risk_level_color(self, risk_level: str) -> str:
        """获取风险分级的颜色代码（用于CLI/HTML展示）

        Args:
            risk_level: 风险分级

        Returns:
            str: 颜色名称
        """
        colors = {
            'suitable': 'cyan',   # 青色 - 适合下转
            'low': 'green',      # 绿色 - 低风险
            'medium': 'yellow',  # 黄色 - 中风险
            'high': 'red'        # 红色 - 高风险
        }
        return colors.get(risk_level, 'white')


def create_scoring_engine(config_path: Optional[str] = None) -> ScoringEngine:
    """便捷函数：创建评分引擎

    Args:
        config_path: 配置文件路径

    Returns:
        ScoringEngine: 评分引擎实例
    """
    if __name__ == "__main__" or not __package__:
        from config_loader import ConfigLoader, load_config
    else:
        from .config_loader import ConfigLoader, load_config
    loader = ConfigLoader(config_path)
    config = loader.load()
    return ScoringEngine(config)


if __name__ == "__main__":
    # 测试评分引擎
    print("=== 评分引擎测试 ===\n")

    if __name__ == "__main__" or not __package__:
        from config_loader import load_config
    else:
        from .config_loader import load_config

    # 加载配置
    config = load_config("config.yaml")
    engine = ScoringEngine(config)

    print(f"权重验证: {'通过' if engine._validate_weights() else '失败'}")
    print(f"阈值配置: suitable={config.thresholds.suitable}, cautious={config.thresholds.cautious}\n")

    # 测试用例
    test_cases = [
        # 案例1: 高分患者 - 适合下转
        {
            'patient_score': 4.5,
            'institution_score': 4.0,
            'risk_score': 4.5,
            'distance_score': 5.0,
            'willingness_score': 5.0
        },
        # 案例2: 中等分数 - 谨慎下转
        {
            'patient_score': 3.0,
            'institution_score': 3.5,
            'risk_score': 3.0,
            'distance_score': 3.0,
            'willingness_score': 3.0
        },
        # 案例3: 低分患者 - 不适合下转
        {
            'patient_score': 1.5,
            'institution_score': 2.0,
            'risk_score': 1.5,
            'distance_score': 1.0,
            'willingness_score': 2.0
        },
    ]

    for i, case in enumerate(test_cases, 1):
        print(f"案例 {i}:")
        print(f"  护理需求={case['patient_score']}, 机构能力={case['institution_score']}, "
              f"风险系数={case['risk_score']}, 距离因素={case['distance_score']}, "
              f"患方意愿={case['willingness_score']}")

        result = engine.evaluate_simple(**case)
        print(f"  总分: {result.total_score}")
        print(f"  风险分级: {result.risk_level}")
        print(f"  建议下转: {'是' if result.can_referral else '否'}")
        print(f"  建议: {result.suggestion}")
        print()

    # 测试风险分级边界
    print("=== 风险分级边界测试 ===")
    thresholds = config.thresholds
    print(f"阈值: suitable>={thresholds.suitable}, cautious>={thresholds.cautious}")

    for score in [5, 10, 14, 15, 20, 25]:
        risk_level, can_referral = engine._calculate_risk_level(score)
        print(f"  分数={score}: risk_level={risk_level}, can_referral={can_referral}")