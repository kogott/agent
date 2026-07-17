"""
意图识别引擎
- 规则快速路径（关键词匹配）
- LLM 少样本分类（高精度兜底）
- 置信度分级处理
"""

import json
import re
import time
import logging
from dataclasses import dataclass, field
from app.llm.client import chat_completion
from app.llm.prompts import INTENT_PROMPT

logger = logging.getLogger(__name__)


# ============================================================
# 数据类
# ============================================================

@dataclass
class IntentResult:
    intent: str          # 主意图: consultation / transaction / complaint / after_sales / chitchat
    sub_intent: str      # 子意图
    confidence: float    # 置信度 0-1
    reasoning: str       # 判断理由
    entities: dict = field(default_factory=dict)  # 提取的实体
    method: str = "llm"  # 识别方法: rule / llm


# ============================================================
# 规则快速路径 — 关键词映射
# ============================================================

# 主意图关键词
INTENT_KEYWORDS: dict[str, list[str]] = {
    "consultation": [
        "多少钱", "价格", "怎么卖", "有货吗", "库存", "规格", "参数",
        "什么时候发货", "什么时候到", "物流", "快递", "到哪里了",
        "退款政策", "退换货政策", "保修", "怎么退", "怎么换",
        "订单状态", "查一下订单", "我的订单",
    ],
    "transaction": [
        "我要退货", "我要退款", "申请退款", "退款", "退钱",
        "改地址", "修改地址", "换个地址",
        "取消订单", "不要了", "取消",
    ],
    "complaint": [
        "投诉", "太差了", "坑人", "骗子", "垃圾", "差评",
        "质量有问题", "坏了", "破损", "瑕疵", "假货",
        "太慢了", "怎么还没到", "等了很久",
        "态度差", "服务不好", "不理人",
    ],
    "after_sales": [
        "维修", "修理", "坏了怎么修",
        "保修", "保质期", "质保",
        "换货", "换一个", "换个新的",
    ],
    "chitchat": [
        "你好", "在吗", "谢谢", "感谢", "再见", "拜拜",
    ],
}

# 子意图关键词
SUB_INTENT_KEYWORDS: dict[str, dict[str, list[str]]] = {
    "consultation": {
        "product": ["商品", "产品", "多少钱", "价格", "规格", "参数", "有货", "库存"],
        "order": ["订单", "查一下", "状态"],
        "logistics": ["物流", "快递", "发货", "到哪", "什么时候到"],
        "policy": ["政策", "规则", "怎么退", "怎么换", "保修期", "会员"],
    },
    "transaction": {
        "return": ["退货", "退回去"],
        "refund": ["退款", "退钱"],
        "change_address": ["改地址", "修改地址", "换地址"],
        "cancel_order": ["取消订单", "不要了"],
    },
    "complaint": {
        "quality": ["质量", "坏了", "破损", "瑕疵", "假货"],
        "delivery_delay": ["太慢", "没到", "等了", "延时", "延误"],
        "service_attitude": ["态度", "服务差", "不理人"],
    },
    "after_sales": {
        "repair": ["维修", "修理"],
        "warranty": ["保修", "保质", "质保"],
        "exchange": ["换货", "换一个", "换个新的"],
    },
}


def rule_based_intent(text: str) -> IntentResult | None:
    """
    基于关键词规则的意图识别
    返回 IntentResult 如果置信度 > 0.9，否则返回 None 转 LLM
    """
    text_lower = text.lower().strip()

    # 1. 匹配主意图
    intent_scores: dict[str, int] = {}
    for intent, keywords in INTENT_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in text_lower)
        if score > 0:
            intent_scores[intent] = score

    if not intent_scores:
        return None

    # 取最高分
    main_intent = max(intent_scores, key=intent_scores.get)
    max_score = intent_scores[main_intent]

    # 检查是否有其他意图得分接近（歧义度高）
    sorted_scores = sorted(intent_scores.values(), reverse=True)
    if len(sorted_scores) >= 2 and sorted_scores[1] >= max_score * 0.7:
        return None  # 歧义较高，交给 LLM

    # 如果只有一个关键词命中且分数低，置信度不够
    if max_score <= 1 and len(text) > 20:
        return None

    # 2. 匹配子意图
    sub_intent = "other"
    if main_intent in SUB_INTENT_KEYWORDS:
        for sub, keywords in SUB_INTENT_KEYWORDS[main_intent].items():
            if any(kw in text_lower for kw in keywords):
                sub_intent = sub
                break

    # 3. 简单实体提取
    entities = _extract_entities(text)

    confidence = min(0.9 + max_score * 0.03, 0.99)
    return IntentResult(
        intent=main_intent,
        sub_intent=sub_intent,
        confidence=round(confidence, 2),
        reasoning=f"规则匹配: 命中关键词{max_score}个",
        entities=entities,
        method="rule",
    )


def _extract_entities(text: str) -> dict:
    """简单正则提取关键实体"""
    entities = {}

    # 订单号: 常见格式
    order_patterns = [r'\b(?:订单号|订单)[：:\s]*(\w{10,30})\b', r'\b((?:ORDER|DD)\d{10,20})\b']
    for pat in order_patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            entities["order_id"] = m.group(1)
            break

    # 手机号
    phone_m = re.search(r'\b1[3-9]\d{9}\b', text)
    if phone_m:
        entities["phone"] = phone_m.group(0)

    # 金额
    money_m = re.search(r'\b\d+\.?\d*\s*元?\b', text)
    if money_m:
        entities["amount"] = money_m.group(0).replace("元", "")

    return entities


# ============================================================
# LLM 意图识别
# ============================================================

async def llm_intent(text: str) -> IntentResult:
    """
    基于 DeepSeek LLM 的意图分类（高精度）
    """
    prompt = INTENT_PROMPT.format(user_message=text)

    try:
        response = await chat_completion(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,  # 低温度保证稳定性
            max_tokens=256,
        )
        content = response.choices[0].message.content.strip()

        # 清理多余标记
        if content.startswith("```json"):
            content = content[7:]
        if content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]

        data = json.loads(content.strip())

        return IntentResult(
            intent=data.get("intent", "consultation"),
            sub_intent=data.get("sub_intent", "other_consult"),
            confidence=float(data.get("confidence", 0.7)),
            reasoning=data.get("reasoning", ""),
            entities=data.get("entities", {}),
            method="llm",
        )

    except Exception as e:
        logger.error(f"LLM意图识别失败: {e}")
        return IntentResult(
            intent="consultation",
            sub_intent="other_consult",
            confidence=0.3,
            reasoning=f"LLM识别异常，降级为默认意图: {e}",
            method="llm",
        )


# ============================================================
# 统一入口
# ============================================================

async def recognize_intent(text: str) -> IntentResult:
    """
    意图识别统一入口
    1. 先走规则快速路径
    2. 规则置信度不够则走 LLM
    3. 低置信度 (< 0.5) 走兜底策略
    """
    start = time.time()

    # Step 1: 规则路径
    result = rule_based_intent(text)
    if result and result.confidence >= 0.9:
        elapsed = (time.time() - start) * 1000
        logger.info(f"[RULE] intent={result.intent}/{result.sub_intent}, conf={result.confidence}, elapsed={elapsed:.1f}ms")
        return result

    # Step 2: LLM 路径
    result = await llm_intent(text)
    elapsed = (time.time() - start) * 1000
    logger.info(f"[LLM] intent={result.intent}/{result.sub_intent}, conf={result.confidence}, elapsed={elapsed:.1f}ms")

    # Step 3: 低置信度兜底
    if result.confidence < 0.5:
        logger.warning(f"[LOW-CONF] intent confidence too low ({result.confidence}), fallback to consultation")
        result.intent = "consultation"
        result.sub_intent = "other_consult"
        result.reasoning += " | 置信度过低，已兜底"

    return result
