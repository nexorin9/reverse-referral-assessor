"""
护理需求评估器 - 评估患者护理需求维度

评估维度：
- 护理等级（1-5级）
- ADL评分（Barthel指数）
- 并发症数
- 病情稳定度
"""

from dataclasses import dataclass
from typing import Dict, Any


@dataclass
class PatientNeedsResult:
    """护理需求评估结果"""
    nursing_level_score: int  # 护理等级得分 1-5
    adl_score: int  # ADL评分得分 1-5
    complications_score: int  # 并发症数得分 1-5（归一化后：0并发症=5, 1-2个=3, 3+=1）
    stability_score: int  # 病情稳定度得分 1-5
    total_score: float  # 总分（加权）
    breakdown: Dict[str, Any]  # 明细


class PatientEvaluator:
    """护理需求评估器"""

    # 护理等级评分规则（1=自理、2=轻度依赖、3=中度依赖、4=重度依赖、5=完全依赖）
    NURSING_LEVEL_SCORES = {
        1: 5,  # 自理 - 5分
        2: 4,  # 轻度依赖 - 4分
        3: 3,  # 中度依赖 - 3分
        4: 2,  # 重度依赖 - 2分
        5: 1,  # 完全依赖 - 1分（需要更多院后护理支持）
    }

    # ADL评分（Barthel指数）换算到1-5分
    # Barthel指数: 0-100分
    ADL_TO_SCORE = {
        (95, 100): 5,  # 完全自理
        (75, 94): 4,   # 轻度依赖
        (50, 74): 3,   # 中度依赖
        (25, 49): 2,   # 重度依赖
        (0, 24): 1,    # 完全依赖
    }

    # 并发症数评分
    COMPLICATIONS_SCORES = {
        0: 0,      # 无并发症 - 0分
        (1, 2): 2, # 1-2个并发症 - 2分
        (3, None): 3,  # 3个及以上 - 3分
    }

    # 病情稳定度评分
    STABILITY_SCORES = {
        'stable': 5,        # 稳定
        'relatively_stable': 3,  # 相对稳定
        'unstable': 1,      # 不稳定
    }

    def evaluate_nursing_level(self, nursing_level: int) -> int:
        """评估护理等级得分

        Args:
            nursing_level: 护理等级 1-5
                1=自理, 2=轻度依赖, 3=中度依赖, 4=重度依赖, 5=完全依赖

        Returns:
            得分 1-5（护理需求越高得分越低，因为不利于下转）
        """
        return self.NURSING_LEVEL_SCORES.get(nursing_level, 3)

    def evaluate_adl(self, adl_score: int) -> int:
        """评估ADL评分得分

        Args:
            adl_score: Barthel指数 0-100

        Returns:
            得分 1-5（ADL越高得分越高，自理能力强）
        """
        for (low, high), score in self.ADL_TO_SCORE.items():
            if low <= adl_score <= high:
                return score
        return 3  # 默认中等

    def evaluate_complications(self, complications_count: int) -> int:
        """评估并发症数得分

        Args:
            complications_count: 并发症数量

        Returns:
            得分 0-3（并发症越多得分越高，转诊风险越大）
        """
        if complications_count == 0:
            return 0
        elif 1 <= complications_count <= 2:
            return 2
        else:  # 3+
            return 3

    def evaluate_stability(self, stability: str) -> int:
        """评估病情稳定度得分

        Args:
            stability: 病情稳定度 - 'stable'(稳定), 'relatively_stable'(相对稳定), 'unstable'(不稳定)

        Returns:
            得分 1-5（越稳定得分越高）
        """
        return self.STABILITY_SCORES.get(stability, 3)

    def evaluate(
        self,
        nursing_level: int,
        adl_score: int,
        complications_count: int,
        stability: str
    ) -> PatientNeedsResult:
        """完整评估患者护理需求

        Args:
            nursing_level: 护理等级 1-5
            adl_score: Barthel指数 0-100
            complications_count: 并发症数量
            stability: 病情稳定度 - 'stable', 'relatively_stable', 'unstable'

        Returns:
            PatientNeedsResult: 护理需求评估结果
        """
        # 计算各维度得分
        nursing_level_score = self.evaluate_nursing_level(nursing_level)
        adl_score_result = self.evaluate_adl(adl_score)
        complications_raw = self.evaluate_complications(complications_count)
        stability_score = self.evaluate_stability(stability)

        # 并发症得分归一化到1-5分制（0→5, 1-2→3, 3+→1）
        if complications_count == 0:
            complications_normalized = 5
        elif 1 <= complications_count <= 2:
            complications_normalized = 3
        else:
            complications_normalized = 1

        # 计算总分（加权平均，归一化到1-5分制）
        total_score = (
            nursing_level_score * 0.30 +
            adl_score_result * 0.25 +
            complications_normalized * 0.20 +
            stability_score * 0.25
        )

        breakdown = {
            'nursing_level': {
                'input': nursing_level,
                'score': nursing_level_score,
                'description': self._get_nursing_level_desc(nursing_level)
            },
            'adl': {
                'input': adl_score,
                'score': adl_score_result,
                'description': self._get_adl_desc(adl_score_result)
            },
            'complications': {
                'input': complications_count,
                'score': complications_normalized,
                'description': self._get_complications_desc(complications_count)
            },
            'stability': {
                'input': stability,
                'score': stability_score,
                'description': self._get_stability_desc(stability)
            }
        }

        return PatientNeedsResult(
            nursing_level_score=nursing_level_score,
            adl_score=adl_score_result,
            complications_score=complications_normalized,
            stability_score=stability_score,
            total_score=round(total_score, 2),
            breakdown=breakdown
        )

    @staticmethod
    def _get_nursing_level_desc(level: int) -> str:
        """获取护理等级描述"""
        descs = {
            1: "自理",
            2: "轻度依赖",
            3: "中度依赖",
            4: "重度依赖",
            5: "完全依赖"
        }
        return descs.get(level, "未知")

    @staticmethod
    def _get_adl_desc(score: int) -> str:
        """获取ADL评分描述"""
        descs = {
            1: "完全依赖",
            2: "重度依赖",
            3: "中度依赖",
            4: "轻度依赖",
            5: "完全自理"
        }
        return descs.get(score, "未知")

    @staticmethod
    def _get_complications_desc(count: int) -> str:
        """获取并发症描述"""
        if count == 0:
            return "无并发症"
        elif 1 <= count <= 2:
            return f"{count}个并发症"
        else:
            return f"{count}个及以上并发症"

    @staticmethod
    def _get_stability_desc(stability: str) -> str:
        """获取病情稳定度描述"""
        descs = {
            'stable': "病情稳定",
            'relatively_stable': "相对稳定",
            'unstable': "病情不稳定"
        }
        return descs.get(stability, "未知")


def evaluate_patient_needs(
    nursing_level: int,
    adl_score: int,
    complications_count: int,
    stability: str
) -> PatientNeedsResult:
    """便捷函数：评估患者护理需求

    Args:
        nursing_level: 护理等级 1-5
        adl_score: Barthel指数 0-100
        complications_count: 并发症数量
        stability: 病情稳定度 - 'stable', 'relatively_stable', 'unstable'

    Returns:
        PatientNeedsResult: 护理需求评估结果
    """
    evaluator = PatientEvaluator()
    return evaluator.evaluate(nursing_level, adl_score, complications_count, stability)


if __name__ == "__main__":
    # 测试护理需求评估
    print("=== 护理需求评估测试 ===\n")

    # 测试用例
    test_cases = [
        # 案例1: 自理能力强，无并发症，病情稳定
        {'nursing_level': 1, 'adl_score': 95, 'complications_count': 0, 'stability': 'stable'},
        # 案例2: 中度依赖，有2个并发症，相对稳定
        {'nursing_level': 3, 'adl_score': 60, 'complications_count': 2, 'stability': 'relatively_stable'},
        # 案例3: 重度依赖，3个并发症，病情不稳定
        {'nursing_level': 4, 'adl_score': 30, 'complications_count': 3, 'stability': 'unstable'},
    ]

    evaluator = PatientEvaluator()

    for i, case in enumerate(test_cases, 1):
        print(f"案例 {i}: 护理等级={case['nursing_level']}, ADL={case['adl_score']}, "
              f"并发症={case['complications_count']}, 稳定度={case['stability']}")
        result = evaluator.evaluate(**case)
        print(f"  护理等级得分: {result.nursing_level_score}")
        print(f"  ADL得分: {result.adl_score}")
        print(f"  并发症得分: {result.complications_score}")
        print(f"  稳定度得分: {result.stability_score}")
        print(f"  总分: {result.total_score}")
        print()