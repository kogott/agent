"""
知识库文档加载与智能分块
- 支持 txt, md, json 格式
- 语义感知分块 (按段落/句子边界)
- 512 token chunk, 128 token overlap
"""

import re
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class Chunk:
    """文档分块"""
    content: str
    chunk_index: int
    doc_id: str
    title: str = ""
    metadata: dict = field(default_factory=dict)


class DocumentLoader:
    """
    文档加载器 — 支持多种格式
    """

    # 粗略估算: 中文约1.5字符=1token
    CHARS_PER_TOKEN = 1.5

    def __init__(self):
        self.chunk_size_chars = int(settings.CHUNK_SIZE * self.CHARS_PER_TOKEN)   # 512 * 1.5 = 768 字
        self.chunk_overlap_chars = int(settings.CHUNK_OVERLAP * self.CHARS_PER_TOKEN)  # 128 * 1.5 = 192 字

    def load_text(self, content: str, doc_id: str, title: str = "") -> list[Chunk]:
        """
        加载纯文本内容并分块
        """
        # 清理文本
        content = self._clean_text(content)
        paragraphs = self._split_paragraphs(content)
        return self._chunk_paragraphs(paragraphs, doc_id, title)

    def load_file(self, file_path: str | Path) -> list[Chunk]:
        """
        从文件加载
        """
        path = Path(file_path)
        doc_id = path.stem
        title = path.name

        if path.suffix == ".json":
            return self._load_json(path, doc_id)
        elif path.suffix == ".md":
            return self.load_text(path.read_text(encoding="utf-8"), doc_id, title)
        else:
            return self.load_text(path.read_text(encoding="utf-8"), doc_id, title)

    def load_faq(self, faq_pairs: list[dict], doc_id: str) -> list[Chunk]:
        """
        加载 FAQ 问答对
        faq_pairs: [{"question": "...", "answer": "..."}, ...]
        """
        chunks = []
        for i, pair in enumerate(faq_pairs):
            content = f"问：{pair['question']}\n答：{pair['answer']}"
            chunks.append(Chunk(
                content=content,
                chunk_index=i,
                doc_id=doc_id,
                title=pair.get("question", "")[:60],
                metadata={"type": "faq", "question": pair["question"]},
            ))
        return chunks

    def _load_json(self, path: Path, doc_id: str) -> list[Chunk]:
        """加载 JSON 格式文档"""
        data = json.loads(path.read_text(encoding="utf-8"))
        # 判断是 FAQ 还是普通文档
        if isinstance(data, list) and data and "question" in data[0]:
            return self.load_faq(data, doc_id)
        else:
            text = json.dumps(data, ensure_ascii=False, indent=2)
            return self.load_text(text, doc_id, path.name)

    def _clean_text(self, text: str) -> str:
        """清理文本：去除多余空白、统一换行"""
        text = re.sub(r'\r\n', '\n', text)
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = re.sub(r' {2,}', ' ', text)
        return text.strip()

    def _split_paragraphs(self, text: str) -> list[str]:
        """
        按段落和句子边界切分
        优先保留自然段落边界，过长的段落再按句子切分
        """
        # 先按段落切分
        paragraphs = re.split(r'\n\s*\n', text)
        result = []

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            if len(para) <= self.chunk_size_chars:
                result.append(para)
            else:
                # 段落过长，按句子切分
                sentences = self._split_sentences(para)
                current_chunk = ""
                for sent in sentences:
                    if len(current_chunk) + len(sent) <= self.chunk_size_chars:
                        current_chunk += sent
                    else:
                        if current_chunk:
                            result.append(current_chunk.strip())
                        # 如果单句就超过 chunk_size，强制截断
                        if len(sent) > self.chunk_size_chars:
                            for j in range(0, len(sent), self.chunk_size_chars):
                                result.append(sent[j:j + self.chunk_size_chars].strip())
                            current_chunk = ""
                        else:
                            current_chunk = sent
                if current_chunk:
                    result.append(current_chunk.strip())

        return result

    def _split_sentences(self, text: str) -> list[str]:
        """中文句子切分"""
        # 保留分隔符
        parts = re.split(r'(?<=[。！？；\.\!\?\;])', text)
        sentences = []
        for part in parts:
            part = part.strip()
            if part:
                sentences.append(part)
        return sentences

    def _chunk_paragraphs(self, paragraphs: list[str], doc_id: str, title: str) -> list[Chunk]:
        """
        将段落列表组装为 Chunk 列表，处理 overlap
        """
        chunks = []
        idx = 0
        carry_over = ""  # 上一个 chunk 的结尾，用作 overlap

        for para in paragraphs:
            # 合并 carry_over 形成 overlap
            if carry_over:
                para = carry_over + para
                carry_over = ""

            # 构建 chunk
            chunk_content = para[:self.chunk_size_chars]

            # 计算下一个 overlap
            if len(para) > self.chunk_size_chars - self.chunk_overlap_chars:
                start = max(0, self.chunk_size_chars - self.chunk_overlap_chars)
                carry_over = para[start:]

            chunks.append(Chunk(
                content=chunk_content,
                chunk_index=idx,
                doc_id=doc_id,
                title=title,
                metadata={"source": doc_id},
            ))
            idx += 1

        return chunks


# 全局单例
loader = DocumentLoader()
