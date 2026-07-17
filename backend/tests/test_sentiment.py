"""
情感分析模块测试
"""

import pytest
from app.engine.sentiment import get_response_strategy


class TestSentimentStrategy:
    """情感响应策略测试"""

    def test_normal_strategy(self):
        strategy = get_response_strategy(1)
        assert strategy["level"] == "normal"
        assert strategy["should_handoff"] is False

        strategy2 = get_response_strategy(2)
        assert strategy2["level"] == "normal"

    def test_mild_strategy(self):
        strategy = get_response_strategy(3)
        assert strategy["level"] == "mild"
        assert strategy["should_handoff"] is False
        assert "主动致歉" in strategy["actions"]

    def test_severe_strategy(self):
        strategy = get_response_strategy(4)
        assert strategy["level"] == "severe"
        assert strategy["should_handoff"] is True

    def test_critical_strategy(self):
        strategy = get_response_strategy(5)
        assert strategy["level"] == "critical"
        assert strategy["should_handoff"] is True
        assert "立即转人工" in strategy["actions"]

    def test_score_clamped(self):
        """测试分数边界"""
        strategy_low = get_response_strategy(1)
        strategy_high = get_response_strategy(5)
        assert strategy_low["level"] == "normal"
        assert strategy_high["level"] == "critical"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
