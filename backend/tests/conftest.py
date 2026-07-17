"""
Pytest 配置 — 确保 backend 目录在 Python path 中
"""

import sys
import os

# 将 backend 目录加入 Python 搜索路径
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)
