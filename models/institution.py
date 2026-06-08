"""机构能力数据模型"""
from dataclasses import dataclass
from typing import List


@dataclass
class InstitutionData:
    """下级医院机构能力数据模型

    Attributes:
        institution_id: 机构唯一标识
        name: 机构名称
        bed_availability_rate: 空床率 (百分比, 0-100)
        equipment_score: 设备能力评分 (1-5)
        nurse_to_bed_ratio: 护床比 (如 "1:4" 表示1名护士照顾4张床)
        departments: 机构覆盖的科室列表
        target_department: 目标转诊科室
    """
    institution_id: str
    name: str
    bed_availability_rate: float  # 0-100 百分比
    equipment_score: int  # 1-5
    nurse_to_bed_ratio: str  # 如 "1:4", "1:6", "1:8"
    departments: List[str]
    target_department: str

    def __post_init__(self):
        """数据验证"""
        if not 0 <= self.bed_availability_rate <= 100:
            raise ValueError(f"空床率必须在0-100之间，实际值: {self.bed_availability_rate}")
        if not 1 <= self.equipment_score <= 5:
            raise ValueError(f"设备能力评分必须在1-5之间，实际值: {self.equipment_score}")

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "institution_id": self.institution_id,
            "name": self.name,
            "bed_availability_rate": self.bed_availability_rate,
            "equipment_score": self.equipment_score,
            "nurse_to_bed_ratio": self.nurse_to_bed_ratio,
            "departments": self.departments,
            "target_department": self.target_department
        }

    def parse_nurse_ratio(self) -> float:
        """解析护床比，返回护士与床位的比例数值

        Returns:
            float: 护士数量与床位数量的比值 (如1:4 返回 0.25)
        """
        parts = self.nurse_to_bed_ratio.split(":")
        if len(parts) != 2:
            raise ValueError(f"护床比格式错误，应为 'X:Y' 格式，实际值: {self.nurse_to_bed_ratio}")
        try:
            nurse = float(parts[0])
            beds = float(parts[1])
            return nurse / beds if beds > 0 else 0
        except ValueError:
            raise ValueError(f"护床比格式错误，无法解析: {self.nurse_to_bed_ratio}")