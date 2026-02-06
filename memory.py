"""
记忆代理与用户画像系统
实现用户对话记忆、特征提取、画像构建和偏差检测功能
"""

import json
import time
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict, field
from collections import defaultdict
import hashlib
from enum import Enum


class InteractionType(Enum):
    """交互类型枚举"""

    QUESTION = "question"
    COMMAND = "command"
    FEEDBACK = "feedback"
    CORRECTION = "correction"
    CLARIFICATION = "clarification"


class ConfidenceLevel(Enum):
    """置信度级别"""

    HIGH = 0.9
    MEDIUM = 0.6
    LOW = 0.3
    VERY_LOW = 0.1


@dataclass
class InteractionRecord:
    """交互记录数据类"""

    user_id: str
    timestamp: float
    user_input: str
    system_response: str
    interaction_type: InteractionType
    session_id: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = asdict(self)
        data["interaction_type"] = self.interaction_type.value
        return data


@dataclass
class UserFeature:
    """用户特征数据类"""

    name: str
    value: Any
    confidence: float
    last_updated: float
    evidence_count: int = 1
    source_type: str = "inferred"  # explicit, inferred, confirmed

    def decay_confidence(self, decay_rate: float = 0.95) -> None:
        """衰减置信度"""
        self.confidence *= decay_rate

    def reinforce(self, new_value: Any, confidence: float) -> None:
        """强化特征"""
        if new_value == self.value:
            # 相同值，增强置信度
            self.confidence = min(1.0, self.confidence + (1 - self.confidence) * 0.3)
        else:
            # 不同值，需要评估
            self.confidence = confidence
            self.value = new_value

        self.evidence_count += 1
        self.last_updated = time.time()


class MemoryAgent:
    """记忆代理类，负责管理用户交互记忆"""

    def __init__(self, max_memories_per_user: int = 1000, memory_decay_days: int = 30):
        """
        初始化记忆代理

        Args:
            max_memories_per_user: 每个用户最大记忆数量
            memory_decay_days: 记忆衰减天数
        """
        self.max_memories_per_user = max_memories_per_user
        self.memory_decay_days = memory_decay_days

        # 记忆存储结构
        self.user_memories: Dict[str, List[InteractionRecord]] = defaultdict(list)
        self.user_sessions: Dict[str, List[str]] = defaultdict(list)

        # 特征缓存
        self.feature_cache: Dict[str, Dict[str, UserFeature]] = defaultdict(dict)

        # 统计信息
        self.stats = {"total_interactions": 0, "active_users": 0, "cache_hits": 0}

    def record_interaction(
        self,
        user_id: str,
        user_input: str,
        system_response: str,
        interaction_type: InteractionType = InteractionType.QUESTION,
        session_id: Optional[str] = None,
        metadata: Optional[Dict] = None,
    ) -> str:
        """
        记录一次交互

        Args:
            user_id: 用户ID
            user_input: 用户输入
            system_response: 系统响应
            interaction_type: 交互类型
            session_id: 会话ID，如未提供则自动生成
            metadata: 元数据

        Returns:
            interaction_id: 交互ID
        """
        if session_id is None:
            session_id = self._generate_session_id(user_id)

        if metadata is None:
            metadata = {}

        # 创建交互记录
        record = InteractionRecord(
            user_id=user_id,
            timestamp=time.time(),
            user_input=user_input,
            system_response=system_response,
            interaction_type=interaction_type,
            session_id=session_id,
            metadata=metadata,
        )

        # 添加到用户记忆
        self.user_memories[user_id].append(record)
        self.user_sessions[user_id].append(session_id)

        # 清理旧记忆
        self._cleanup_old_memories(user_id)

        # 更新统计
        self.stats["total_interactions"] += 1
        if user_id not in self.stats:
            self.stats["active_users"] = len(self.user_memories)

        # 生成交互ID
        interaction_id = hashlib.md5(
            f"{user_id}_{record.timestamp}".encode()
        ).hexdigest()[:12]

        return interaction_id

    def get_user_memories(
        self, user_id: str, limit: int = 50, start_time: Optional[float] = None
    ) -> List[InteractionRecord]:
        """
        获取用户记忆

        Args:
            user_id: 用户ID
            limit: 返回数量限制
            start_time: 开始时间戳

        Returns:
            交互记录列表
        """
        if user_id not in self.user_memories:
            return []

        memories = self.user_memories[user_id]

        # 按时间过滤
        if start_time is not None:
            memories = [m for m in memories if m.timestamp >= start_time]

        # 按时间倒序排序并限制数量
        memories.sort(key=lambda x: x.timestamp, reverse=True)
        return memories[:limit]

    def get_session_memories(
        self, user_id: str, session_id: str
    ) -> List[InteractionRecord]:
        """
        获取特定会话的记忆

        Args:
            user_id: 用户ID
            session_id: 会话ID

        Returns:
            会话内的交互记录
        """
        return [
            record
            for record in self.user_memories.get(user_id, [])
            if record.session_id == session_id
        ]

    def search_memories(
        self, user_id: str, query: str, limit: int = 10
    ) -> List[Tuple[InteractionRecord, float]]:
        """
        搜索相关记忆（简单关键词匹配）

        Args:
            user_id: 用户ID
            query: 搜索查询
            limit: 结果数量限制

        Returns:
            (记忆记录, 相关度) 列表
        """
        if user_id not in self.user_memories:
            return []

        query_terms = set(query.lower().split())
        results = []

        for record in self.user_memories[user_id][-100:]:  # 搜索最近100条
            text = f"{record.user_input} {record.system_response}".lower()
            score = sum(1 for term in query_terms if term in text) / len(query_terms)

            if score > 0:
                # 时间衰减因子（越近的记忆权重越高）
                time_factor = 1.0 - (time.time() - record.timestamp) / (
                    86400 * 30
                )  # 30天衰减
                time_factor = max(0.1, time_factor)

                final_score = score * time_factor
                results.append((record, final_score))

        # 按相关度排序
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:limit]

    def _cleanup_old_memories(self, user_id: str) -> None:
        """清理旧记忆"""
        if user_id not in self.user_memories:
            return

        cutoff_time = time.time() - (self.memory_decay_days * 86400)
        self.user_memories[user_id] = [
            m for m in self.user_memories[user_id] if m.timestamp > cutoff_time
        ]

        # 限制最大数量
        if len(self.user_memories[user_id]) > self.max_memories_per_user:
            self.user_memories[user_id] = self.user_memories[user_id][
                -self.max_memories_per_user :
            ]

    def _generate_session_id(self, user_id: str) -> str:
        """生成会话ID"""
        timestamp = int(time.time() * 1000)
        return f"{user_id}_{timestamp}"


class UserProfileSystem:
    """用户画像系统"""

    def __init__(self, memory_agent: MemoryAgent):
        """
        初始化用户画像系统

        Args:
            memory_agent: 记忆代理实例
        """
        self.memory_agent = memory_agent

        # 用户画像存储
        self.user_profiles: Dict[str, Dict[str, UserFeature]] = defaultdict(dict)

        # 特征提取器配置
        self.feature_config = {
            "competence_level": {
                "keywords": {
                    "beginner": [
                        "how to",
                        "what is",
                        "explain",
                        "basic",
                        "简单",
                        "基础",
                        "入门",
                    ],
                    "intermediate": [
                        "implement",
                        "optimize",
                        "improve",
                        "实现",
                        "优化",
                        "改进",
                    ],
                    "expert": [
                        "architecture",
                        "scalability",
                        "performance",
                        "架构",
                        "扩展性",
                        "性能",
                    ],
                }
            },
            "preference_style": {
                "keywords": {
                    "detailed": ["详细", "step by step", "explain in detail", "具体"],
                    "concise": ["简短", "brief", "concise", "简单回答"],
                    "example_based": [
                        "example",
                        "示例",
                        "show me",
                        "demonstrate",
                        "演示",
                    ],
                }
            },
        }

        # 偏差检测阈值
        self.bias_thresholds = {
            "consistency_threshold": 0.7,
            "confidence_threshold": 0.5,
            "anomaly_std_threshold": 3.0,
        }

    def extract_features_from_interaction(
        self, user_id: str, interaction: InteractionRecord
    ) -> Dict[str, UserFeature]:
        """
        从单次交互中提取特征

        Args:
            user_id: 用户ID
            interaction: 交互记录

        Returns:
            提取的特征字典
        """
        features = {}
        text = interaction.user_input.lower()

        # 1. 能力水平特征提取
        competence_score = self._assess_competence_level(text)
        features["competence_level"] = UserFeature(
            name="competence_level",
            value=competence_score,
            confidence=self._calculate_confidence(text, "competence_level"),
            last_updated=interaction.timestamp,
        )

        # 2. 偏好风格特征提取
        preference_style = self._detect_preference_style(text)
        features["preference_style"] = UserFeature(
            name="preference_style",
            value=preference_style,
            confidence=self._calculate_confidence(text, "preference_style"),
            last_updated=interaction.timestamp,
        )

        # 3. 交互频率特征
        features["interaction_frequency"] = UserFeature(
            name="interaction_frequency",
            value=self._calculate_interaction_frequency(user_id),
            confidence=0.8,
            last_updated=interaction.timestamp,
        )

        # 4. 主题兴趣特征
        topics = self._extract_topics(text)
        features["topics_of_interest"] = UserFeature(
            name="topics_of_interest",
            value=topics,
            confidence=0.6,
            last_updated=interaction.timestamp,
        )

        return features

    def update_user_profile(
        self, user_id: str, new_features: Dict[str, UserFeature]
    ) -> Dict[str, UserFeature]:
        """
        更新用户画像

        Args:
            user_id: 用户ID
            new_features: 新提取的特征

        Returns:
            更新后的用户画像
        """
        if user_id not in self.user_profiles:
            self.user_profiles[user_id] = {}

        profile = self.user_profiles[user_id]

        for feature_name, new_feature in new_features.items():
            if feature_name in profile:
                # 现有特征，进行融合
                old_feature = profile[feature_name]

                # 检查一致性
                is_consistent = self._check_feature_consistency(
                    old_feature, new_feature
                )

                if is_consistent:
                    # 一致，增强特征
                    old_feature.reinforce(new_feature.value, new_feature.confidence)
                else:
                    # 不一致，需要处理偏差
                    self._handle_feature_inconsistency(
                        user_id, feature_name, old_feature, new_feature
                    )
            else:
                # 新特征，直接添加
                profile[feature_name] = new_feature

        # 应用特征衰减
        self._apply_feature_decay(user_id)

        return profile

    def detect_bias_and_errors(
        self, user_id: str, new_interaction: InteractionRecord
    ) -> Dict[str, Any]:
        """
        检测画像偏差和错误

        Args:
            user_id: 用户ID
            new_interaction: 新交互记录

        Returns:
            检测结果
        """
        if user_id not in self.user_profiles:
            return {"has_bias": False, "details": []}

        profile = self.user_profiles[user_id]
        new_features = self.extract_features_from_interaction(user_id, new_interaction)

        biases = []

        for feature_name, new_feature in new_features.items():
            if feature_name in profile:
                old_feature = profile[feature_name]

                # 1. 检查置信度偏差
                if (
                    new_feature.confidence
                    < self.bias_thresholds["confidence_threshold"]
                ):
                    biases.append(
                        {
                            "feature": feature_name,
                            "type": "low_confidence",
                            "old_value": old_feature.value,
                            "new_value": new_feature.value,
                            "confidence": new_feature.confidence,
                        }
                    )

                # 2. 检查数值异常（对于数值型特征）
                if isinstance(new_feature.value, (int, float)) and isinstance(
                    old_feature.value, (int, float)
                ):
                    # 简单标准差检测（实际应用中应使用更复杂的统计方法）
                    if (
                        abs(new_feature.value - old_feature.value)
                        > self.bias_thresholds["anomaly_std_threshold"]
                    ):
                        biases.append(
                            {
                                "feature": feature_name,
                                "type": "value_anomaly",
                                "old_value": old_feature.value,
                                "new_value": new_feature.value,
                                "deviation": abs(new_feature.value - old_feature.value),
                            }
                        )

                # 3. 检查逻辑一致性
                if not self._check_feature_consistency(old_feature, new_feature):
                    biases.append(
                        {
                            "feature": feature_name,
                            "type": "inconsistency",
                            "old_value": old_feature.value,
                            "new_value": new_feature.value,
                        }
                    )

        return {
            "has_bias": len(biases) > 0,
            "bias_count": len(biases),
            "details": biases,
        }

    def get_user_profile_summary(self, user_id: str) -> Dict[str, Any]:
        """
        获取用户画像摘要

        Args:
            user_id: 用户ID

        Returns:
            画像摘要
        """
        if user_id not in self.user_profiles:
            return {"error": "用户画像不存在"}

        profile = self.user_profiles[user_id]

        summary = {
            "user_id": user_id,
            "feature_count": len(profile),
            "features": {},
            "last_updated": (
                max([f.last_updated for f in profile.values()]) if profile else 0
            ),
            "confidence_summary": {},
        }

        # 按特征类别组织
        for feature_name, feature in profile.items():
            summary["features"][feature_name] = {
                "value": feature.value,
                "confidence": feature.confidence,
                "evidence_count": feature.evidence_count,
                "last_updated": datetime.fromtimestamp(
                    feature.last_updated
                ).isoformat(),
            }

            # 置信度统计
            conf_level = (
                "high"
                if feature.confidence > 0.7
                else "medium" if feature.confidence > 0.4 else "low"
            )

            if conf_level not in summary["confidence_summary"]:
                summary["confidence_summary"][conf_level] = 0
            summary["confidence_summary"][conf_level] += 1

        return summary

    def _assess_competence_level(self, text: str) -> float:
        """评估能力水平"""
        score = 0.5  # 默认中等

        # 关键词分析
        beginner_keywords = self.feature_config["competence_level"]["keywords"][
            "beginner"
        ]
        intermediate_keywords = self.feature_config["competence_level"]["keywords"][
            "intermediate"
        ]
        expert_keywords = self.feature_config["competence_level"]["keywords"]["expert"]

        beginner_count = sum(1 for kw in beginner_keywords if kw in text)
        intermediate_count = sum(1 for kw in intermediate_keywords if kw in text)
        expert_count = sum(1 for kw in expert_keywords if kw in text)

        total = beginner_count + intermediate_count + expert_count

        if total > 0:
            # 加权计算
            score = (
                beginner_count * 0.2 + intermediate_count * 0.5 + expert_count * 0.8
            ) / total

        return round(score, 2)

    def _detect_preference_style(self, text: str) -> str:
        """检测偏好风格"""
        style_scores = {}

        for style, keywords in self.feature_config["preference_style"][
            "keywords"
        ].items():
            score = sum(1 for kw in keywords if kw in text)
            style_scores[style] = score

        # 返回最高分的风格
        if not any(style_scores.values()):
            return "balanced"

        return max(style_scores.items(), key=lambda x: x[1])[0]

    def _calculate_confidence(self, text: str, feature_type: str) -> float:
        """计算特征置信度"""
        # 基于关键词出现次数和文本长度
        word_count = len(text.split())

        if feature_type == "competence_level":
            # 能力水平的置信度计算
            if word_count < 5:
                return 0.3
            elif word_count < 10:
                return 0.6
            else:
                return 0.8
        elif feature_type == "preference_style":
            # 偏好风格的置信度计算
            if word_count < 3:
                return 0.4
            else:
                return 0.7

        return 0.5

    def _calculate_interaction_frequency(self, user_id: str) -> float:
        """计算交互频率"""
        memories = self.memory_agent.get_user_memories(user_id, limit=100)

        if len(memories) < 2:
            return 0.0

        # 计算时间间隔
        timestamps = sorted([m.timestamp for m in memories])
        intervals = [
            timestamps[i + 1] - timestamps[i] for i in range(len(timestamps) - 1)
        ]

        if not intervals:
            return 0.0

        avg_interval = np.mean(intervals)

        # 转换为频率（交互/天）
        frequency = 86400 / avg_interval if avg_interval > 0 else 0

        # 归一化到0-1范围
        normalized_freq = min(frequency / 10, 1.0)  # 假设每天10次为最高频

        return round(normalized_freq, 2)

    def _extract_topics(self, text: str) -> List[str]:
        """提取主题（简化版本）"""
        topics = []
        common_topics = {
            "python": ["python", "pandas", "numpy", "django", "flask"],
            "web": ["html", "css", "javascript", "react", "vue"],
            "data": ["data", "analysis", "visualization", "machine learning", "ai"],
            "system": ["system", "linux", "windows", "macos", "server"],
            "devops": ["docker", "kubernetes", "ci/cd", "deploy", "server"],
        }

        text_lower = text.lower()
        for topic, keywords in common_topics.items():
            if any(keyword in text_lower for keyword in keywords):
                topics.append(topic)

        return topics[:3]  # 最多返回3个主题

    def _check_feature_consistency(
        self, old_feature: UserFeature, new_feature: UserFeature
    ) -> bool:
        """检查特征一致性"""
        # 对于数值型特征
        if isinstance(old_feature.value, (int, float)) and isinstance(
            new_feature.value, (int, float)
        ):
            diff = abs(old_feature.value - new_feature.value)
            threshold = 0.3  # 30%变化阈值

            if isinstance(old_feature.value, float) and old_feature.value != 0:
                change_ratio = diff / abs(old_feature.value)
                return change_ratio < threshold
            else:
                return diff < threshold

        # 对于类别型特征
        return old_feature.value == new_feature.value

    def _handle_feature_inconsistency(
        self,
        user_id: str,
        feature_name: str,
        old_feature: UserFeature,
        new_feature: UserFeature,
    ) -> None:
        """处理特征不一致"""
        # 简单策略：以置信度更高的为准
        if new_feature.confidence > old_feature.confidence:
            # 新特征置信度更高，更新
            old_feature.value = new_feature.value
            old_feature.confidence = new_feature.confidence
        else:
            # 旧特征置信度更高，降低新特征的权重
            old_feature.confidence *= 0.9  # 轻微降低旧特征置信度

    def _apply_feature_decay(self, user_id: str) -> None:
        """应用特征衰减"""
        if user_id not in self.user_profiles:
            return

        profile = self.user_profiles[user_id]
        current_time = time.time()

        for feature_name, feature in profile.items():
            # 30天衰减周期
            days_since_update = (current_time - feature.last_updated) / 86400

            if days_since_update > 7:  # 超过7天开始衰减
                decay_factor = 0.99 ** (days_since_update - 7)
                feature.confidence *= decay_factor

                # 如果置信度过低，移除特征
                if feature.confidence < 0.1:
                    del profile[feature_name]


def test_memory_agent_and_profile_system():
    """测试记忆代理和用户画像系统"""

    print("=" * 60)
    print("记忆代理与用户画像系统测试")
    print("=" * 60)

    # 1. 创建记忆代理
    memory_agent = MemoryAgent(max_memories_per_user=50, memory_decay_days=7)
    print("✓ 记忆代理创建成功")

    # 2. 创建用户画像系统
    profile_system = UserProfileSystem(memory_agent)
    print("✓ 用户画像系统创建成功")

    # 3. 模拟用户交互
    test_user_id = "user_12345"

    # 模拟不同类型的问题
    test_interactions = [
        (
            "Python基础问题：如何定义一个函数？",
            "在Python中，使用def关键字定义函数...",
            InteractionType.QUESTION,
        ),
        (
            "请详细解释一下机器学习中的过拟合问题",
            "过拟合是指模型在训练数据上表现太好...",
            InteractionType.QUESTION,
        ),
        (
            "给我一个快速排序的代码示例",
            "def quick_sort(arr):\n    if len(arr) <= 1:\n        return arr...",
            InteractionType.COMMAND,
        ),
        (
            "不对，我刚才问的是冒泡排序，不是快速排序",
            "抱歉，理解错了。冒泡排序的实现如下...",
            InteractionType.CORRECTION,
        ),
        (
            "我需要一个复杂的数据分析方案，处理百万级数据",
            "对于百万级数据分析，建议使用Pandas和Dask...",
            InteractionType.QUESTION,
        ),
    ]

    print(f"\n模拟用户交互 (用户ID: {test_user_id}):")
    print("-" * 40)

    for i, (user_input, system_response, interaction_type) in enumerate(
        test_interactions, 1
    ):
        # 记录交互
        interaction_id = memory_agent.record_interaction(
            user_id=test_user_id,
            user_input=user_input,
            system_response=system_response,
            interaction_type=interaction_type,
            metadata={"test_round": i},
        )

        # 获取最近交互
        recent_interactions = memory_agent.get_user_memories(test_user_id, limit=1)

        if recent_interactions:
            # 提取特征
            features = profile_system.extract_features_from_interaction(
                test_user_id, recent_interactions[0]
            )

            # 更新画像
            profile_system.update_user_profile(test_user_id, features)

            # 检测偏差
            bias_result = profile_system.detect_bias_and_errors(
                test_user_id, recent_interactions[0]
            )

            print(f"交互{i}: {user_input[:30]}...")
            print(f"  特征提取: {list(features.keys())}")
            print(f"  偏差检测: {'有偏差' if bias_result['has_bias'] else '无偏差'}")

    # 4. 获取用户画像摘要
    print(f"\n用户画像摘要:")
    print("-" * 40)
    profile_summary = profile_system.get_user_profile_summary(test_user_id)

    if "error" not in profile_summary:
        print(f"用户ID: {profile_summary['user_id']}")
        print(f"特征数量: {profile_summary['feature_count']}")
        print(f"最后更新: {profile_summary.get('last_updated', 'N/A')}")

        print("\n特征详情:")
        for feature_name, feature_info in profile_summary.get("features", {}).items():
            print(f"  {feature_name}:")
            print(f"    值: {feature_info.get('value', 'N/A')}")
            print(f"    置信度: {feature_info.get('confidence', 0):.2f}")
            print(f"    证据数: {feature_info.get('evidence_count', 0)}")

    # 5. 测试记忆搜索
    print(f"\n记忆搜索测试:")
    print("-" * 40)
    search_results = memory_agent.search_memories(test_user_id, "排序", limit=2)

    if search_results:
        print(f"搜索'排序'找到 {len(search_results)} 条相关记忆:")
        for i, (record, score) in enumerate(search_results, 1):
            print(f"  结果{i} (相关度: {score:.2f}):")
            print(f"    用户: {record.user_input[:40]}...")
            print(
                f"    时间: {datetime.fromtimestamp(record.timestamp).strftime('%H:%M:%S')}"
            )
    else:
        print("  未找到相关记忆")

    # 6. 测试会话管理
    print(f"\n会话管理测试:")
    print("-" * 40)
    sessions = memory_agent.user_sessions.get(test_user_id, [])
    print(f"用户有 {len(set(sessions))} 个会话")

    if sessions:
        first_session = sessions[0]
        session_memories = memory_agent.get_session_memories(
            test_user_id, first_session
        )
        print(f"第一个会话有 {len(session_memories)} 条记忆")

    # 7. 系统统计
    print(f"\n系统统计:")
    print("-" * 40)
    print(f"总交互数: {memory_agent.stats['total_interactions']}")
    print(f"活跃用户数: {memory_agent.stats['active_users']}")

    print("\n" + "=" * 60)
    print("测试完成！")
    print("=" * 60)


if __name__ == "__main__":
    # 运行测试
    test_memory_agent_and_profile_system()
