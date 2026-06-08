"""
机构能力评估器 - 评估下级医院接收能力维度

评估维度：
- 空床率
- 设备能力
- 护理配比
- 科室覆盖
"""

from dataclasses import dataclass
from typing import Dict, Any, List


@dataclass
class InstitutionEvaluationResult:
    """机构能力评估结果"""
    bed_availability_score: int  # 空床率得分 1-5
    equipment_score: int  # 设备能力得分 1-5
    nurse_ratio_score: int  # 护理配比得分 1-5
    department_coverage_score: int  # 科室覆盖得分 1-5
    total_score: float  # 总分（加权）
    breakdown: Dict[str, Any]  # 明细


class InstitutionEvaluator:
    """机构能力评估器"""

    # 空床率评分（空床率越高，得分越高，接收能力越强）
    BED_AVAILABILITY_SCORES = {
        (30, 100): 5,   # ≥30% = 5分
        (20, 29): 4,    # 20-29% = 4分
        (10, 19): 3,    # 10-19% = 3分
        (5, 9): 2,      # 5-9% = 2分
        (0, 4): 1,      # <5% = 1分
    }

    # 护理配比评分（护床比越高，护士越多，得分越高）
    NURSE_RATIO_SCORES = {
        (0.25, float('inf')): 5,  # ≥1:4 (≥0.25) = 5分
        (0.167, 0.249): 4,         # ≥1:6 (≥0.167) 但 <1:4 = 4分
        (0.125, 0.166): 3,         # ≥1:8 (≥0.125) 但 <1:6 = 3分
        (0, 0.124): 1,             # <1:8 = 1分
    }

    # 科室覆盖评分
    DEPARTMENT_SCORES = {
        'both_exist': 5,      # 目标科室在大小医院都存在 = 5分
        'only_large': 3,      # 目标科室仅在大医院存在 = 3分
    }

    def evaluate_bed_availability(self, bed_rate: float) -> int:
        """评估空床率得分

        Args:
            bed_rate: 空床率 (百分比, 0-100)

        Returns:
            得分 1-5（空床率越高得分越高）
        """
        for (low, high), score in self.BED_AVAILABILITY_SCORES.items():
            if low <= bed_rate <= high:
                return score
        return 1  # 默认最低分

    def evaluate_equipment(self, equipment_score: int, equipment_list: List[str] = None) -> int:
        """评估设备能力得分

        Args:
            equipment_score: 设备能力评分 (1-5)
            equipment_list: 可选，设备列表（目前未使用，保留扩展性）

        Returns:
            得分 1-5
        """
        # 如果直接传入评分，使用传入值
        if 1 <= equipment_score <= 5:
            return equipment_score
        return 3  # 默认中等

    def evaluate_nurse_ratio(self, nurse_ratio: str) -> int:
        """评估护理配比得分

        Args:
            nurse_ratio: 护床比字符串 (如 "1:4", "1:6", "1:8")

        Returns:
            得分 1-5（护床比越高得分越高）
        """
        # 解析护床比
        parts = nurse_ratio.split(":")
        if len(parts) != 2:
            return 3  # 默认中等
        try:
            nurse = float(parts[0])
            beds = float(parts[1])
            if beds <= 0:
                return 1
            ratio = nurse / beds
        except ValueError:
            return 3  # 默认中等

        # 匹配评分规则
        for (low, high), score in self.NURSE_RATIO_SCORES.items():
            if low <= ratio <= high:
                return score
        return 1

    def evaluate_department_coverage(
        self,
        target_department: str,
        large_hospital_departments: List[str],
        small_hospital_departments: List[str]
    ) -> int:
        """评估科室覆盖得分

        Args:
            target_department: 目标转诊科室
            large_hospital_departments: 大医院拥有的科室列表
            small_hospital_departments: 下级医院拥有的科室列表

        Returns:
            得分 1-5（目标科室在下级医院也存在则得高分）
        """
        in_small = target_department in small_hospital_departments
        in_large = target_department in large_hospital_departments

        if in_small:
            return self.DEPARTMENT_SCORES['both_exist']  # 5分
        elif in_large:
            return self.DEPARTMENT_SCORES['only_large']  # 3分
        else:
            return 1  # 科室不存在

    def evaluate(
        self,
        bed_availability_rate: float,
        equipment_score: int,
        nurse_to_bed_ratio: str,
        target_department: str,
        large_hospital_departments: List[str],
        small_hospital_departments: List[str]
    ) -> InstitutionEvaluationResult:
        """完整评估机构能力

        Args:
            bed_availability_rate: 空床率 (百分比, 0-100)
            equipment_score: 设备能力评分 (1-5)
            nurse_to_bed_ratio: 护床比 (如 "1:4", "1:6", "1:8")
            target_department: 目标转诊科室
            large_hospital_departments: 大医院拥有的科室列表
            small_hospital_departments: 下级医院拥有的科室列表

        Returns:
            InstitutionEvaluationResult: 机构能力评估结果
        """
        # 计算各维度得分
        bed_score = self.evaluate_bed_availability(bed_availability_rate)
        equip_score = self.evaluate_equipment(equipment_score)
        nurse_score = self.evaluate_nurse_ratio(nurse_to_bed_ratio)
        dept_score = self.evaluate_department_coverage(
            target_department,
            large_hospital_departments,
            small_hospital_departments
        )

        # 计算总分（加权平均）
        # 空床率权重30%，设备能力权重25%，护理配比权重25%，科室覆盖权重20%
        total_score = (
            bed_score * 0.30 +
            equip_score * 0.25 +
            nurse_score * 0.25 +
            dept_score * 0.20
        )

        breakdown = {
            'bed_availability': {
                'input': bed_availability_rate,
                'score': bed_score,
                'description': self._get_bed_availability_desc(bed_availability_rate)
            },
            'equipment': {
                'input': equipment_score,
                'score': equip_score,
                'description': self._get_equipment_desc(equipment_score)
            },
            'nurse_ratio': {
                'input': nurse_to_bed_ratio,
                'score': nurse_score,
                'description': self._get_nurse_ratio_desc(nurse_to_bed_ratio)
            },
            'department_coverage': {
                'input': target_department,
                'score': dept_score,
                'description': self._get_department_desc(
                    target_department,
                    large_hospital_departments,
                    small_hospital_departments
                )
            }
        }

        return InstitutionEvaluationResult(
            bed_availability_score=bed_score,
            equipment_score=equip_score,
            nurse_ratio_score=nurse_score,
            department_coverage_score=dept_score,
            total_score=round(total_score, 2),
            breakdown=breakdown
        )

    @staticmethod
    def _get_bed_availability_desc(rate: float) -> str:
        """获取空床率描述"""
        if rate >= 30:
            return f"充足（{rate}%）"
        elif rate >= 20:
            return f"较好（{rate}%）"
        elif rate >= 10:
            return f"一般（{rate}%）"
        elif rate >= 5:
            return f"紧张（{rate}%）"
        else:
            return f"满床（{rate}%）"

    @staticmethod
    def _get_equipment_desc(score: int) -> str:
        """获取设备能力描述"""
        descs = {
            1: "设备简陋",
            2: "设备较差",
            3: "设备一般",
            4: "设备较好",
            5: "设备齐全"
        }
        return descs.get(score, "未知")

    @staticmethod
    def _get_nurse_ratio_desc(ratio: str) -> str:
        """获取护理配比描述"""
        desc_map = {
            '1:4': "护床比1:4（充足）",
            '1:6': "护床比1:6（良好）",
            '1:8': "护床比1:8（一般）",
        }
        return desc_map.get(ratio, f"护床比{ratio}")

    @staticmethod
    def _get_department_desc(
        target: str,
        large_depts: List[str],
        small_depts: List[str]
    ) -> str:
        """获取科室覆盖描述"""
        in_small = target in small_depts
        in_large = target in large_depts

        if in_small:
            return f"科室【{target}】在下级医院存在"
        elif in_large:
            return f"科室【{target}】仅在大医院存在，下级医院无"
        else:
            return f"科室【{target}】在两家医院都不存在"


def evaluate_institution(
    bed_availability_rate: float,
    equipment_score: int,
    nurse_to_bed_ratio: str,
    target_department: str,
    large_hospital_departments: List[str],
    small_hospital_departments: List[str]
) -> InstitutionEvaluationResult:
    """便捷函数：评估下级医院机构能力

    Args:
        bed_availability_rate: 空床率 (百分比, 0-100)
        equipment_score: 设备能力评分 (1-5)
        nurse_to_bed_ratio: 护床比 (如 "1:4", "1:6", "1:8")
        target_department: 目标转诊科室
        large_hospital_departments: 大医院拥有的科室列表
        small_hospital_departments: 下级医院拥有的科室列表

    Returns:
        InstitutionEvaluationResult: 机构能力评估结果
    """
    evaluator = InstitutionEvaluator()
    return evaluator.evaluate(
        bed_availability_rate,
        equipment_score,
        nurse_to_bed_ratio,
        target_department,
        large_hospital_departments,
        small_hospital_departments
    )


if __name__ == "__main__":
    # 测试机构能力评估
    print("=== 机构能力评估测试 ===\n")

    # 测试用例
    test_cases = [
        # 案例1: 空床充足，设备良好，护理配比充足，科室存在
        {
            'bed_availability_rate': 35,
            'equipment_score': 4,
            'nurse_to_bed_ratio': '1:4',
            'target_department': '内科',
            'large_hospital_departments': ['内科', '外科', '儿科', '妇产科'],
            'small_hospital_departments': ['内科', '外科', '儿科']
        },
        # 案例2: 空床紧张，设备一般，护理配比较低，科室不存在
        {
            'bed_availability_rate': 8,
            'equipment_score': 3,
            'nurse_to_bed_ratio': '1:10',
            'target_department': '重症医学科',
            'large_hospital_departments': ['内科', '外科', '重症医学科'],
            'small_hospital_departments': ['内科', '外科']
        },
        # 案例3: 空床一般，设备较好，护理配比一般，科室存在
        {
            'bed_availability_rate': 15,
            'equipment_score': 4,
            'nurse_to_bed_ratio': '1:8',
            'target_department': '康复科',
            'large_hospital_departments': ['内科', '外科', '康复科'],
            'small_hospital_departments': ['内科', '外科', '康复科']
        },
    ]

    evaluator = InstitutionEvaluator()

    for i, case in enumerate(test_cases, 1):
        print(f"案例 {i}:")
        print(f"  空床率={case['bed_availability_rate']}%, 设备评分={case['equipment_score']}, "
              f"护床比={case['nurse_to_bed_ratio']}, 目标科室={case['target_department']}")
        result = evaluator.evaluate(**case)
        print(f"  空床率得分: {result.bed_availability_score}")
        print(f"  设备能力得分: {result.equipment_score}")
        print(f"  护理配比得分: {result.nurse_ratio_score}")
        print(f"  科室覆盖得分: {result.department_coverage_score}")
        print(f"  总分: {result.total_score}")
        print()