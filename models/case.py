"""转诊案例数据模型"""
from dataclasses import dataclass
from typing import Optional
from .patient import PatientData
from .institution import InstitutionData


@dataclass
class ReferralCase:
    """转诊案例模型 - 整合患者+机构+风险系数+距离因素

    Attributes:
        case_id: 案例唯一标识
        patient: 患者数据
        institution: 机构数据
        risk_coefficient: 风险系数
            "stable_period"=稳定期, "observation_period"=观察期, "acute"=急症
        return_visit_history: 既往返诊记录次数
        transfer_time_minutes: 转诊耗时（分钟）
        patient_willingness: 患方意愿
            "agree"=同意, "hesitant"=犹豫, "refuse"=拒绝
        distance_factor: 距离因素额外评分 (1-5, 由转诊耗时决定)
    """
    case_id: str
    patient: PatientData
    institution: InstitutionData
    risk_coefficient: str  # "stable_period", "observation_period", "acute"
    return_visit_history: int
    transfer_time_minutes: int
    patient_willingness: str  # "agree", "hesitant", "refuse"
    distance_factor: Optional[int] = None  # 可选，默认由transfer_time_minutes计算

    def __post_init__(self):
        """数据验证"""
        valid_risk = ["stable_period", "observation_period", "acute"]
        if self.risk_coefficient not in valid_risk:
            raise ValueError(f"风险系数必须是 {valid_risk} 之一")
        if self.return_visit_history < 0:
            raise ValueError(f"既往返诊记录不能为负数: {self.return_visit_history}")
        if self.transfer_time_minutes < 0:
            raise ValueError(f"转诊耗时不能为负数: {self.transfer_time_minutes}")
        valid_willingness = ["agree", "hesitant", "refuse"]
        if self.patient_willingness not in valid_willingness:
            raise ValueError(f"患方意愿必须是 {valid_willingness} 之一")

    def get_distance_score(self) -> int:
        """根据转诊耗时计算距离因素评分

        Returns:
            int: 距离因素评分 (1-5)
               <30分钟=5分, 30-60分钟=4分, 60-120分钟=3分, >120分钟=1分
        """
        if self.distance_factor is not None:
            return self.distance_factor
        minutes = self.transfer_time_minutes
        if minutes < 30:
            return 5
        elif minutes < 60:
            return 4
        elif minutes < 120:
            return 3
        else:
            return 1