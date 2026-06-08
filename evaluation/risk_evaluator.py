"""
风险系数评估器 - 评估转诊风险系数和距离因素

评估维度：
- 病情紧急度
- 既往返诊记录
- 转诊耗时
- 患方意愿
"""

from dataclasses import dataclass
from typing import Dict, Any, Optional


@dataclass
class RiskFactorsResult:
    """风险因素评估结果"""
    urgency_score: int  # 病情紧急度得分 1-5
    referral_history_score: int  # 既往返诊记录得分 1-5
    distance_time_score: int  # 转诊耗时得分 1-5
    willingness_score: int  # 患方意愿得分 1-5
    total_score: float  # 总分（加权）
    breakdown: Dict[str, Any]  # 明细


class RiskEvaluator:
    """风险系数评估器"""

    # 病情紧急度评分（稳定期=5分、观察期=3分、急症=1分）
    URGENCY_SCORES = {
        'stable': 5,           # 稳定期
        'observation': 3,      # 观察期
        'acute': 1, # 急症
    }

    # 既往返诊记录评分（无返诊=5分、1次=3分、≥2次=1分）
    REFERRAL_HISTORY_SCORES = {
        0: 5,  # 无返诊记录
        1: 3,  # 1次返诊
        2: 1,  # 2次及以上返诊
    }

    # 转诊耗时评分（分钟）
    DISTANCE_TIME_SCORES = {
        (0, 30): 5,      # <30分钟
        (31, 60): 4,     # 30-60分钟
        (61, 120): 3,    # 60-120分钟
        (121, None): 1,  # >120分钟
    }

    # 患方意愿评分（同意=5分、犹豫=3分、拒绝=1分）
    WILLINGNESS_SCORES = {
        'agree': 5, # 同意
        'hesitate': 3, # 犹豫
        'refuse': 1,     # 拒绝
    }

    def evaluate_urgency(self, urgency: str) -> int:
        """评估病情紧急度得分

        Args:
            urgency: 病情紧急度 - 'stable'(稳定期), 'observation'(观察期), 'acute'(急症)

        Returns:
            得分 1-5（越紧急得分越低，转诊风险越高）
        """
        return self.URGENCY_SCORES.get(urgency, 3)

    def evaluate_referral_history(self, history_count: int) -> int:
        """评估既往返诊记录得分

        Args:
            history_count: 既往返诊次数

        Returns:
            得分 1-5（返诊次数越多得分越低）
        """
        if history_count == 0:
            return 5
        elif history_count == 1:
            return 3
        else:
            return 1

    def evaluate_distance_time(self, minutes: int) -> int:
        """评估转诊耗时得分

        Args:
            minutes: 转诊耗时（分钟）

        Returns:
            得分 1-5（耗时越短得分越高）
        """
        if minutes <= 30:
            return 5
        elif minutes <= 60:
            return 4
        elif minutes <= 120:
            return 3
        else:
            return 1

    def evaluate_willingness(self, willingness: str) -> int:
        """评估患方意愿得分

        Args:
            willingness: 患方意愿 - 'agree'(同意), 'hesitate'(犹豫), 'refuse'(拒绝)

        Returns:
            得分 1-5（越同意得分越高）
        """
        return self.WILLINGNESS_SCORES.get(willingness, 3)

    def evaluate(
        self,
        urgency: str,
        referral_history: int,
        distance_minutes: int,
        willingness: str
    ) -> RiskFactorsResult:
        """完整评估风险因素

        Args:
            urgency: 病情紧急度 - 'stable', 'observation', 'acute'
            referral_history: 既往返诊次数
            distance_minutes: 转诊耗时（分钟）
            willingness: 患方意愿 - 'agree', 'hesitate', 'refuse'

        Returns:
            RiskFactorsResult: 风险因素评估结果
        """
        # 计算各维度得分
        urgency_score = self.evaluate_urgency(urgency)
        referral_history_score = self.evaluate_referral_history(referral_history)
        distance_time_score = self.evaluate_distance_time(distance_minutes)
        willingness_score = self.evaluate_willingness(willingness)

        # 计算总分（简单平均）
        total_score = (
            urgency_score * 0.30 +
            referral_history_score * 0.25 +
            distance_time_score * 0.25 +
            willingness_score * 0.20
        )

        breakdown = {
            'urgency': {
                'input': urgency,
                'score': urgency_score,
                'description': self._get_urgency_desc(urgency)
            },
            'referral_history': {
                'input': referral_history,
                'score': referral_history_score,
                'description': self._get_referral_history_desc(referral_history)
            },
            'distance_minutes': {
                'input': distance_minutes,
                'score': distance_time_score,
                'description': self._get_distance_time_desc(distance_minutes)
            },
            'willingness': {
                'input': willingness,
                'score': willingness_score,
                'description': self._get_willingness_desc(willingness)
            }
        }

        return RiskFactorsResult(
            urgency_score=urgency_score,
            referral_history_score=referral_history_score,
            distance_time_score=distance_time_score,
            willingness_score=willingness_score,
            total_score=round(total_score, 2),
            breakdown=breakdown
        )

    @staticmethod
    def _get_urgency_desc(urgency: str) -> str:
        """获取病情紧急度描述"""
        descs = {
            'stable': "稳定期",
            'observation': "观察期",
            'acute': "急症"
        }
        return descs.get(urgency, "未知")

    @staticmethod
    def _get_referral_history_desc(count: int) -> str:
        """获取返诊记录描述"""
        if count == 0:
            return "无返诊记录"
        elif count == 1:
            return "1次返诊"
        else:
            return f"{count}次及以上返诊"

    @staticmethod
    def _get_distance_time_desc(minutes: int) -> str:
        """获取转诊耗时描述"""
        if minutes <= 30:
            return "转诊耗时短（≤30分钟）"
        elif minutes <= 60:
            return "转诊耗时中等（30-60分钟）"
        elif minutes <= 120:
            return "转诊耗时较长（60-120分钟）"
        else:
            return "转诊耗时长（>120分钟）"

    @staticmethod
    def _get_willingness_desc(willingness: str) -> str:
        """获取患方意愿描述"""
        descs = {
            'agree': "同意下转",
            'hesitate': "犹豫不决",
            'refuse': "拒绝下转"
        }
        return descs.get(willingness, "未知")


def evaluate_risk_factors(
    urgency: str,
    referral_history: int,
    distance_minutes: int,
    willingness: str
) -> RiskFactorsResult:
    """便捷函数：评估风险因素

    Args:
        urgency: 病情紧急度 - 'stable', 'observation', 'acute'
        referral_history: 既往返诊次数
        distance_minutes: 转诊耗时（分钟）
        willingness: 患方意愿 - 'agree', 'hesitate', 'refuse'

    Returns:
        RiskFactorsResult: 风险因素评估结果
    """
    evaluator = RiskEvaluator()
    return evaluator.evaluate(urgency, referral_history, distance_minutes, willingness)


def evaluate_distance(
    distance_minutes: int,
    willingness: str,
    urgency: str = 'stable'
) -> Dict[str, Any]:
    """便捷函数：评估距离因素

    Args:
        distance_minutes: 转诊耗时（分钟）
        willingness: 患方意愿
        urgency: 病情紧急度（默认稳定期）

    Returns:
        包含距离评估结果的字典
    """
    evaluator = RiskEvaluator()
    result = evaluator.evaluate(urgency, 0, distance_minutes, willingness)
    return {
        'distance_minutes': distance_minutes,
        'distance_score': result.distance_time_score,
        'willingness_score': result.willingness_score,
        'urgency_score': result.urgency_score,
        'total_score': result.total_score,
        'description': evaluator._get_distance_time_desc(distance_minutes)
    }


if __name__ == "__main__":
    # 测试风险因素评估
    print("=== 风险因素评估测试 ===\n")

    # 测试用例
    test_cases = [
        # 案例1: 稳定期，无返诊，距离近，同意
        {'urgency': 'stable', 'referral_history': 0, 'distance_minutes': 20, 'willingness': 'agree'},
        # 案例2: 观察期，1次返诊，距离中等，犹豫
        {'urgency': 'observation', 'referral_history': 1, 'distance_minutes': 45, 'willingness': 'hesitate'},
        # 案例3: 急症，2次返诊，距离远，拒绝
        {'urgency': 'acute', 'referral_history': 2, 'distance_minutes': 150, 'willingness': 'refuse'},
    ]

    evaluator = RiskEvaluator()

    for i, case in enumerate(test_cases, 1):
        print(f"案例 {i}: 紧急度={case['urgency']}, 返诊次数={case['referral_history']}, "
              f"距离={case['distance_minutes']}分钟, 意愿={case['willingness']}")
        result = evaluator.evaluate(**case)
        print(f"  紧急度得分: {result.urgency_score}")
        print(f"  返诊记录得分: {result.referral_history_score}")
        print(f"  距离耗时得分: {result.distance_time_score}")
        print(f"  意愿得分: {result.willingness_score}")
        print(f"  总分: {result.total_score}")
        print()

    # 测试 evaluate_distance 便捷函数
    print("=== 距离因素便捷函数测试 ===")
    distance_result = evaluate_distance(30, 'agree')
    print(f"距离30分钟，同意: {distance_result}")