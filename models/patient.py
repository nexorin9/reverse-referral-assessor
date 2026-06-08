"""患者数据模型"""
from dataclasses import dataclass
from typing import Optional


@dataclass
class PatientData:
    """患者数据模型

    Attributes:
        patient_id: 患者唯一标识
        nursing_level: 护理等级 (1-5)
            1=自理, 2=轻度依赖, 3=中度依赖, 4=重度依赖, 5=完全依赖
        adl_score: ADL评分 (Barthel指数, 0-100)
        complications_count: 并发症数量
        condition_stability: 病情稳定度
            "stable"=稳定, "relatively_stable"=相对稳定, "unstable"=不稳定
    """
    patient_id: str
    nursing_level: int  # 1-5
    adl_score: int  # 0-100, Barthel指数
    complications_count: int
    condition_stability: str  # "stable", "relatively_stable", "unstable"

    def __post_init__(self):
        """数据验证"""
        if not 1 <= self.nursing_level <= 5:
            raise ValueError(f"护理等级必须在1-5之间，实际值: {self.nursing_level}")
        if not 0 <= self.adl_score <= 100:
            raise ValueError(f"ADL评分必须在0-100之间，实际值: {self.adl_score}")
        if self.complications_count < 0:
            raise ValueError(f"并发症数量不能为负数: {self.complications_count}")
        valid_stability = ["stable", "relatively_stable", "unstable"]
        if self.condition_stability not in valid_stability:
            raise ValueError(f"病情稳定度必须是 {valid_stability} 之一")

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "patient_id": self.patient_id,
            "nursing_level": self.nursing_level,
            "adl_score": self.adl_score,
            "complications_count": self.complications_count,
            "condition_stability": self.condition_stability
        }