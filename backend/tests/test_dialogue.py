"""
对话管理模块测试
"""

import pytest
from app.engine.dialogue import DialogueContext, DialogueManager


class TestDialogueManager:
    """对话管理测试"""

    def test_new_context(self):
        ctx = DialogueContext(conversation_id="test_conv_001")
        assert ctx.turn_count == 0
        assert ctx.messages == []
        assert ctx.summary == ""

    def test_add_turn(self):
        ctx = DialogueContext(conversation_id="test_conv_002")
        # Note: 需要 Redis 环境运行集成测试，这里仅验证数据结构
        assert ctx.turn_count == 0
        # 模拟添加消息
        ctx.messages.append({"role": "user", "content": "你好"})
        ctx.messages.append({"role": "assistant", "content": "你好！有什么可以帮你的？"})
        ctx.turn_count += 1
        assert ctx.turn_count == 1
        assert len(ctx.messages) == 2

    def test_build_messages(self):
        manager = DialogueManager()
        ctx = DialogueContext(conversation_id="test_conv_003")
        ctx.messages = [
            {"role": "user", "content": "我的订单什么时候到？"},
            {"role": "assistant", "content": "请问您的订单号是什么？"},
        ]
        ctx.summary = "用户咨询物流进度"

        messages = manager.build_messages(
            ctx=ctx,
            system_prompt="你是一个客服，公司名：{company_name}，知识：{knowledge_context}，历史摘要：{conversation_summary}",
            current_user_msg="DD20260115001",
            knowledge_context="物流查询请提供订单号",
        )

        assert len(messages) == 4  # system + user + assistant + current_user
        assert messages[0]["role"] == "system"
        assert "{company_name}" not in messages[0]["content"]  # 已格式化
        assert messages[3]["content"] == "DD20260115001"

    def test_entity_tracking(self):
        ctx = DialogueContext(conversation_id="test_conv_004")
        ctx.entities = {"order_id": "DD20260115001", "phone": "13812345678"}
        assert ctx.entities["order_id"] == "DD20260115001"

    def test_unresolved_counter(self):
        ctx = DialogueContext(conversation_id="test_conv_005")
        assert ctx.unresolved_turns == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
