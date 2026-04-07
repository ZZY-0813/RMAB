#!/usr/bin/env python3
"""
测试 RMABFramework 的检索功能 - 详细版
"""

import os
os.environ['KIMI_API_KEY'] = 'dummy'

import sys
sys.path.insert(0, 'src')

from main_ucr import RMABFramework
from agents.base_agent import AgentContext

print("="*60)
print("测试 RMABFramework - 详细")
print("="*60)
print()

# 初始化框架
framework = RMABFramework()

# 直接测试 retrieval_agent
query = "pcr"
print(f"查询: {query}")
print()

# 创建 context（模拟 requirement_agent 之后）
from models.ucr_dag import UCRDAG
context = AgentContext(query=query)
context.odg = UCRDAG(name="TestProtocol")

print("执行 retrieval_agent...")
context = framework.retrieval_agent.execute(context)

print()
print("检索结果:")
if context.knowledge:
    k = context.knowledge
    print(f"  total_docs: {k.get('total_docs')}")
    print(f"  primitives: {len(k.get('primitives', []))}")
    print(f"  examples: {len(k.get('examples', []))}")
    print(f"  constraints: {len(k.get('constraints', []))}")
    print(f"  ucr_protocols: {len(k.get('ucr_protocols', []))}")
    print(f"  keywords: {k.get('keywords')}")
else:
    print("  没有知识包!")

print()
print("="*60)
