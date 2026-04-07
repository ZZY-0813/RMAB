#!/usr/bin/env python3
"""
测试设置了 odg 后的检索
"""

import os
os.environ['KIMI_API_KEY'] = 'dummy'

import sys
sys.path.insert(0, 'src')

from agents.retrieval_agent_ucr import RetrievalAgent
from agents.base_agent import AgentContext
from models.ucr_dag import UCRDAG

agent = RetrievalAgent()

# 创建 context 并设置 odg（模拟 requirement_agent 之后的状态）
context = AgentContext(query='执行PCR扩增')
context.odg = UCRDAG(name='TestProtocol')

print('Before retrieval:')
print(f'  context.query = {context.query}')
print(f'  context.odg = {context.odg}')

result = agent.execute(context)

print()
print('After retrieval:')
k = result.knowledge
print(f'  total_docs = {k.get("total_docs")}')
print(f'  primitives = {len(k.get("primitives", []))}')
print(f'  examples = {len(k.get("examples", []))}')
print(f'  ucr_protocols = {len(k.get("ucr_protocols", []))}')
