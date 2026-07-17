"""
情感分析模块
- DeepSeek LLM 情感评分 (1-5级)
- 分级响应策略
"""

import json
import logging
from dataclasses import dataclass
from app.llm.client import chat_completion
from app.llm.prompts import SENTIMENT_PROMPT
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class SentimentResult:
    score: int             # 1-5级
    emotion: str           # 情感标签
    reasoning: str = ""    # 判断理由
    keywords: list[str] | None = None  # 触发关键词


async def analyze_sentiment(text: str) -> SentimentResult:
    """
    分析用户消息情感状态

    Returns:
        SentimentResult: score 1-5, emotion 标签
    """
    try:
        prompt = SENTIMENT_PROMPT.format(user_message=text)
        response = await chat_completion(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=200,
        )
        content = response.choices[0].message.content.strip()

        # 清理
        if content.startswith("```json"):
            content = content[7:]
        if content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]

        data = json.loads(content.strip())
        score = int(data.get("score", 2))
        # 钳位 1-5
        score = max(1, min(5, score))

        return SentimentResult(
            score=score,
            emotion=data.get("emotion", "neutral"),
            reasoning=data.get("reasoning", ""),
            keywords=data.get("keywords", []),
        )

    except Exception as e:
        logger.error(f"情感分析失败: {e}")
        return SentimentResult(score=2, emotion="neutral", reasoning=f"分析异常，降级为正常: {e}")


def get_response_strategy(score: int) -> dict:
    """
    根据情感评分返回响应策略

    Returns:
        {
            "level": "normal" | "mild" | "severe",
            "tone": "对话语气调整",
            "actions": ["额外执行的操作"],
            "should_handoff": bool,
        }
    """
    if score <= 2:
        return {
            "level": "normal",
            "tone": "标准客服语气，积极高效",
            "actions": [],
            "should_handoff": False,
        }
    elif score == 3:
        return {
            "level": "mild",
            "tone": "先致歉安抚，再解决问题，语气柔和",
            "actions": ["主动致歉", "优先推荐补偿方案", "加速处理"],
            "should_handoff": False,
        }
    elif score == 4:
        return {
            "level": "severe",
            "tone": "郑重道歉，承诺快速处理",
            "actions": ["郑重道歉", "标记高优先级", "主动转人工选项"],
            "should_handoff": True,
        }
    else:  # score == 5
        return {
            "level": "critical",
            "tone": "极度重视，立即转人工",
            "actions": ["立即转人工", "标记紧急", "通知主管"],
            "should_handoff": True,
        }
