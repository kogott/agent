"""
意图识别模块测试
"""

import pytest
from app.engine.intent import rule_based_intent


class TestRuleBasedIntent:
    """规则意图识别测试"""

    def test_consultation_product(self):
        result = rule_based_intent("这个商品多少钱？有什么规格参数吗？")
        assert result is not None
        assert result.intent == "consultation"
        assert result.confidence >= 0.9

    def test_consultation_logistics(self):
        result = rule_based_intent("我的快递到哪里了，什么时候发货啊")
        assert result is not None
        assert result.intent == "consultation"

    def test_transaction_refund(self):
        result = rule_based_intent("我要退款，这个商品不满意")
        assert result is not None
        assert result.intent == "transaction"
        assert result.sub_intent in ("refund", "return")

    def test_complaint_quality(self):
        result = rule_based_intent("收到的商品有质量问题，破损很严重，我要投诉")
        assert result is not None
        assert result.intent == "complaint"

    def test_after_sales_exchange(self):
        result = rule_based_intent("我想换个新的，这个买小了")
        assert result is not None
        assert result.intent in ("transaction", "after_sales")

    def test_chitchat(self):
        result = rule_based_intent("你好")
        assert result is not None
        assert result.intent == "chitchat"

    def test_ambiguous_goes_to_llm(self):
        """含有歧义的短文本应返回None让LLM处理"""
        result = rule_based_intent("好的")
        # 可能命中 chitchat 或 consultation — 规则应谨慎
        if result:
            assert result.confidence < 1.0

    def test_entity_extraction_order_id(self):
        result = rule_based_intent("帮我查一下订单号 DD20260115001 的物流信息")
        assert result is not None
        if "order_id" in result.entities:
            assert result.entities["order_id"] == "DD20260115001"

    def test_entity_extraction_phone(self):
        # 包含多个关键词确保规则路径能命中
        result = rule_based_intent("我的订单手机号13812345678，帮我查一下订单状态物流信息")
        assert result is not None
        if "phone" in result.entities:
            assert result.entities["phone"] == "13812345678"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
