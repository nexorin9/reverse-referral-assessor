"""
配置加载器 - 从 config.yaml 加载评估维度权重配置
支持 CLI 参数覆盖默认权重
"""

import os
from dataclasses import dataclass, field
from typing import Optional
import yaml


@dataclass
class PatientWeights:
    """患者护理需求内部权重"""
    nursing_level: float = 0.30
    adl_score: float = 0.25
    complications: float = 0.20
    stability: float = 0.25


@dataclass
class InstitutionWeights:
    """机构能力内部权重"""
    bed_availability: float = 0.30
    equipment: float = 0.25
    nurse_ratio: float = 0.20
    department_coverage: float = 0.25


@dataclass
class RiskWeights:
    """风险系数内部权重"""
    urgency: float = 0.50
    readmission_history: float = 0.50


@dataclass
class DistanceWeights:
    """距离因素内部权重"""
    travel_time: float = 0.40
    patient_willingness: float = 0.30
    distance_overall: float = 0.30


@dataclass
class DimensionWeights:
    """评估维度权重配置（主维度权重）"""
    patient_needs: float = 0.25
    institution_capacity: float = 0.25
    risk_factors: float = 0.20
    distance: float = 0.15
    patient_willingness: float = 0.15


@dataclass
class ThresholdConfig:
    """评分阈值配置"""
    suitable: int = 15
    cautious: int = 10


@dataclass
class Config:
    """完整配置对象"""
    weights: DimensionWeights = field(default_factory=DimensionWeights)
    thresholds: ThresholdConfig = field(default_factory=ThresholdConfig)
    patient_weights: PatientWeights = field(default_factory=PatientWeights)
    institution_weights: InstitutionWeights = field(default_factory=InstitutionWeights)
    risk_weights: RiskWeights = field(default_factory=RiskWeights)
    distance_weights: DistanceWeights = field(default_factory=DistanceWeights)


class ConfigLoader:
    """配置加载器类"""

    DEFAULT_CONFIG_PATH = "config.yaml"

    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or self.DEFAULT_CONFIG_PATH
        self._config: Optional[Config] = None

    def load(self) -> Config:
        """从 YAML 文件加载配置"""
        if not os.path.exists(self.config_path):
            # 如果配置文件不存在，返回默认配置
            return Config()

        with open(self.config_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)

        if not data:
            return Config()

        # 解析主维度权重
        weights_data = data.get('weights', {})
        weights = DimensionWeights(
            patient_needs=weights_data.get('patient_needs', 0.25),
            institution_capacity=weights_data.get('institution_capacity', 0.25),
            risk_factors=weights_data.get('risk_factors', 0.20),
            distance=weights_data.get('distance', 0.15),
            patient_willingness=weights_data.get('patient_willingness', 0.15)
        )

        # 解析阈值配置
        thresholds_data = data.get('thresholds', {})
        thresholds = ThresholdConfig(
            suitable=thresholds_data.get('suitable', 15),
            cautious=thresholds_data.get('cautious', 10)
        )

        # 解析患者权重
        patient_weights_data = data.get('patient_weights', {})
        patient_weights = PatientWeights(
            nursing_level=patient_weights_data.get('nursing_level', 0.30),
            adl_score=patient_weights_data.get('adl_score', 0.25),
            complications=patient_weights_data.get('complications', 0.20),
            stability=patient_weights_data.get('stability', 0.25)
        )

        # 解析机构权重
        institution_weights_data = data.get('institution_weights', {})
        institution_weights = InstitutionWeights(
            bed_availability=institution_weights_data.get('bed_availability', 0.30),
            equipment=institution_weights_data.get('equipment', 0.25),
            nurse_ratio=institution_weights_data.get('nurse_ratio', 0.20),
            department_coverage=institution_weights_data.get('department_coverage', 0.25)
        )

        # 解析风险权重
        risk_weights_data = data.get('risk_weights', {})
        risk_weights = RiskWeights(
            urgency=risk_weights_data.get('urgency', 0.50),
            readmission_history=risk_weights_data.get('readmission_history', 0.50)
        )

        # 解析距离权重
        distance_weights_data = data.get('distance_weights', {})
        distance_weights = DistanceWeights(
            travel_time=distance_weights_data.get('travel_time', 0.40),
            patient_willingness=distance_weights_data.get('patient_willingness', 0.30),
            distance_overall=distance_weights_data.get('distance_overall', 0.30)
        )

        self._config = Config(
            weights=weights,
            thresholds=thresholds,
            patient_weights=patient_weights,
            institution_weights=institution_weights,
            risk_weights=risk_weights,
            distance_weights=distance_weights
        )

        return self._config

    @property
    def config(self) -> Config:
        """获取配置对象（懒加载）"""
        if self._config is None:
            self._config = self.load()
        return self._config

    def get_config(self) -> Config:
        """获取配置对象的公开方法"""
        return self.config

    def validate_weights(self) -> bool:
        """验证权重之和是否等于1"""
        if self._config is None:
            return False
        total = (
            self._config.weights.patient_needs +
            self._config.weights.institution_capacity +
            self._config.weights.risk_factors +
            self._config.weights.distance +
            self._config.weights.patient_willingness
        )
        return abs(total - 1.0) < 0.001

    def override_weight(self, dimension: str, value: float):
        """覆盖特定维度的权重（CLI参数覆盖）"""
        if self._config is None:
            self.load()

        if dimension == 'patient_needs':
            self._config.weights.patient_needs = value
        elif dimension == 'institution_capacity':
            self._config.weights.institution_capacity = value
        elif dimension == 'risk_factors':
            self._config.weights.risk_factors = value
        elif dimension == 'distance':
            self._config.weights.distance = value
        elif dimension == 'patient_willingness':
            self._config.weights.patient_willingness = value

    def reset_to_defaults(self):
        """重置为默认配置"""
        self._config = Config()


def load_config(config_path: Optional[str] = None) -> Config:
    """便捷函数：加载配置"""
    loader = ConfigLoader(config_path)
    return loader.load()


if __name__ == "__main__":
    # 测试配置加载
    loader = ConfigLoader()
    config = loader.load()

    print("配置加载成功!")
    print(f"患者护理需求权重: {config.weights.patient_needs}")
    print(f"机构能力权重: {config.weights.institution_capacity}")
    print(f"风险系数权重: {config.weights.risk_factors}")
    print(f"距离因素权重: {config.weights.distance}")
    print(f"患方意愿权重: {config.weights.patient_willingness}")
    print(f"权重验证: {'通过' if loader.validate_weights() else '失败'}")
    print(f"适合下转阈值: >= {config.thresholds.suitable}")
    print(f"谨慎下转阈值: {config.thresholds.cautious} - {config.thresholds.suitable - 1}")