"""
LLM 建议生成模块 - 为评估结果生成自然语言建议

功能：
- 调用 LLM API 生成个性化建议（可选功能）
- 当 API key 不存在时，使用预定义模板兜底
- 根据风险分级和维度得分生成针对性建议
"""
import os
import json
from typing import Dict, Optional

# 中文字符映射
DIMENSION_NAMES_CN = {
    "patient_needs": "护理需求",
    "institution_capacity": "机构能力",
    "risk_factors": "风险系数",
    "distance": "距离因素",
    "patient_willingness": "患方意愿"
}

RISK_LEVEL_NAMES_CN = {
    "suitable": "适合下转",
    "low": "低风险（谨慎下转）",
    "medium": "中风险",
    "high": "高风险"
}

# 预定义建议模板
ADVICE_TEMPLATES = {
    "suitable": {
        "title": "适合下转",
        "default": "评估结果显示该患者整体状况良好，具备下转至下级医院继续康复的条件。",
        "details": []
    },
    "low": {
        "title": "低风险（谨慎下转）",
        "default": "评估结果显示该患者可考虑下转，但需密切关注病情变化，建议在病情持续稳定后再实施转诊。",
        "details": []
    },
    "medium": {
        "title": "中风险",
        "default": "评估结果显示该患者下转存在一定风险，建议在病情进一步稳定后再评估转诊可行性。",
        "details": []
    },
    "high": {
        "title": "高风险",
        "default": "评估结果显示该患者目前不适合下转，建议继续在上级医院治疗，加强病情监控。",
        "details": []
    }
}

# 维度评分阈值（低于此值需要特别关注）
DIMENSION_WARNING_THRESHOLD = 3.0


def _generate_dimension_advice(dimension_scores: Dict[str, float]) -> list:
    """生成各维度需要注意的建议

    Args:
        dimension_scores: 各维度得分字典

    Returns:
        list: 维度建议列表
    """
    advices = []

    for dim_key, score in dimension_scores.items():
        dim_name = DIMENSION_NAMES_CN.get(dim_key, dim_key)

        if score < DIMENSION_WARNING_THRESHOLD:
            if dim_key == "patient_needs":
                if score < 2.5:
                    advices.append(f"护理需求较高（得分{score:.1f}），需确保下级医院具备相应护理能力")
                else:
                    advices.append(f"护理需求处于中等水平（得分{score:.1f}），转诊后需关注护理连续性")
            elif dim_key == "institution_capacity":
                if score < 2.5:
                    advices.append(f"目标机构接收能力较弱（得分{score:.1f}），建议选择能力更强的机构")
                else:
                    advices.append(f"目标机构能力一般（得分{score:.1f}），转诊前应确认所需设备和床位")
            elif dim_key == "risk_factors":
                if score < 2.5:
                    advices.append(f"转诊风险较高（得分{score:.1f}），建议加强病情监控后再评估")
                else:
                    advices.append(f"存在一定转诊风险（得分{score:.1f}），需密切关注病情变化")
            elif dim_key == "distance":
                if score < 2.5:
                    advices.append(f"转诊距离较远（得分{score:.1f}），需评估患者转运耐受性")
                else:
                    advices.append(f"转诊距离适中（得分{score:.1f}），但需提前协调转运事宜")
            elif dim_key == "patient_willingness":
                if score < 2.5:
                    advices.append(f"患方意愿较低（得分{score:.1f}），建议加强沟通以提高配合度")
                else:
                    advices.append(f"患方存在一定顾虑（得分{score:.1f}），建议做好解释工作")

    return advices


def _build_prompt_from_result(result) -> str:
    """从评估结果构建 LLM prompt

    Args:
        result: EvaluationResult 对象

    Returns:
        str: 构造的 prompt
    """
    risk_name = RISK_LEVEL_NAMES_CN.get(result.risk_level, result.risk_level)

    dimension_text = "\n".join([
        f"- {DIMENSION_NAMES_CN.get(k, k)}：{v:.1f}/5"
        for k, v in result.dimension_scores.items()
    ])

    prompt = f"""反向转诊可行性评估结果分析：

案例ID：{result.case_id}
总分：{result.total_score:.1f}/25
风险分级：{risk_name}
建议下转：{"是" if result.can_referral else "否"}

各维度得分：
{dimension_text}

请根据以上评估结果，为医护人员提供简明的下一步行动建议。要求：
1. 针对评分较低的维度给出具体关注点
2. 建议应当务实、可操作
3. 语言简洁专业，符合医院工作习惯
4. 100字以内
"""
    return prompt


def _call_llm_api(prompt: str, api_key: Optional[str] = None) -> Optional[str]:
    """调用 LLM API 生成建议

    Args:
        prompt: 输入 prompt
        api_key: API key，如果为 None 则使用环境变量 ANTHROPIC_API_KEY

    Returns:
        str: LLM 返回的建议，如果调用失败则返回 None
    """
    try:
        import anthropic

        key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            return None

        client = anthropic.Anthropic(api_key=key)

        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=300,
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            system="你是一位专业的医院转诊协调顾问，熟悉反向转诊业务，提供简洁专业的建议。"
        )

        return response.content[0].text.strip()

    except Exception as e:
        print(f"LLM API 调用失败: {e}", file=__import__("sys").stderr)
        return None


def _get_template_advice(result) -> str:
    """使用模板生成建议

    Args:
        result: EvaluationResult 对象

    Returns:
        str: 生成的建议文本
    """
    risk_level = result.risk_level
    template = ADVICE_TEMPLATES.get(risk_level, ADVICE_TEMPLATES["medium"])

    # 生成维度建议
    dimension_advices = _generate_dimension_advice(result.dimension_scores)

    # 构建完整建议
    advice_parts = [template["default"]]

    if dimension_advices:
        advice_parts.append("重点关注：")
        for da in dimension_advices:
            advice_parts.append(f"  • {da}")

    return "\n".join(advice_parts)


def generate_advice(result, api_key: Optional[str] = None) -> str:
    """生成评估建议

    优先调用 LLM API，如果 API key 不存在或调用失败，则使用模板兜底。

    Args:
        result: EvaluationResult 对象
        api_key: 可选的 API key

    Returns:
        str: 自然语言建议文本
    """
    # 检查是否有可用的 API key
    key = api_key or os.environ.get("ANTHROPIC_API_KEY")

    if key:
        # 有 API key，尝试调用 LLM
        prompt = _build_prompt_from_result(result)
        llm_advice = _call_llm_api(prompt, key)

        if llm_advice:
            return llm_advice

    # 降级到模板建议
    return _get_template_advice(result)


def generate_advice_for_batch(results: list, api_key: Optional[str] = None) -> list:
    """为批量评估结果生成建议

    Args:
        results: EvaluationResult 对象列表
        api_key: 可选的 API key

    Returns:
        list: 建议文本列表（与 results 一一对应）
    """
    return [generate_advice(result, api_key) for result in results]


if __name__ == "__main__":
    # 测试建议生成
    print("=== LLM 建议生成测试 ===\n")

    # 模拟评估结果
    class MockResult:
        def __init__(self, risk_level, dimension_scores):
            self.case_id = "TEST_001"
            self.total_score = 16.5
            self.risk_level = risk_level
            self.can_referral = risk_level in ["suitable", "low"]
            self.dimension_scores = dimension_scores
            self.suggestion = ""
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

    # 测试各种风险级别
    test_cases = [
        ("suitable", {"patient_needs": 4.5, "institution_capacity": 4.0, "risk_factors": 4.5, "distance": 4.0, "patient_willingness": 5.0}),
        ("low", {"patient_needs": 3.5, "institution_capacity": 3.0, "risk_factors": 3.0, "distance": 3.5, "patient_willingness": 3.0}),
        ("medium", {"patient_needs": 2.5, "institution_capacity": 2.0, "risk_factors": 2.5, "distance": 3.0, "patient_willingness": 2.0}),
        ("high", {"patient_needs": 1.5, "institution_capacity": 1.5, "risk_factors": 1.5, "distance": 2.0, "patient_willingness": 1.5}),
    ]

    for risk_level, scores in test_cases:
        result = MockResult(risk_level, scores)
        print(f"风险级别: {risk_level}")
        print("-" * 40)
        advice = generate_advice(result)
        print(advice)
        print()