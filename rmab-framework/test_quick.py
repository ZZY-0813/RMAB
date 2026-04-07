#!/usr/bin/env python3
"""
快速测试
"""

import os
os.environ['KIMI_API_KEY'] = 'dummy'
os.environ['KIMI_API_KEY'] = 'dummy'

import sys
sys.path.insert(0, 'src')

from main_ucr import RMABFramework

print("初始化...")
framework = RMABFramework()

print(f"数据库文档数: {framework.retrieval_agent.retriever.vector_store.count()}")

print("\n测试检索 'pcr':")
from agents.base_agent import AgentContext
from models.ucr_dag import UCRDAG

context = AgentContext(query='pcr')
context.odg = UCRDAG(name='Test')

context = framework.retrieval_agent.execute(context)

k = context.knowledge
print(f"total_docs: {k.get('total_docs')}")
print(f"primitives: {len(k.get('primitives', []))}")
print(f"examples: {len(k.get('examples', []))}")
print(f"ucr_protocols: {len(k.get('ucr_protocols', []))}")
