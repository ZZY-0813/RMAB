#!/usr/bin/env python3
"""
调试 main_ucr.py 的检索流程
"""

import os
os.environ['KIMI_API_KEY'] = 'dummy'

import sys
sys.path.insert(0, 'src')

from agents.requirement_agent_ucr import RequirementAgent
from agents.retrieval_agent_ucr import RetrievalAgent
from agents.base_agent import AgentContext

print("="*60)
print("调试 main_ucr.py 检索流程")
print("="*60)
print()

# 初始化 Agents
req_agent = RequirementAgent()
ret_agent = RetrievalAgent()

# 测试查询
query = "pcr"
print(f"查询: {query}")
print()

# 创建 context
context = AgentContext(query=query)

# 步骤 1: 需求解析
print("步骤 1: 需求解析...")
try:
    context = req_agent.execute(context)
    if context.odg:
        print(f"  DAG: {len(context.odg.nodes)} 节点, {len(context.odg.edges)} 边")
    else:
        print("  没有 DAG")
except Exception as e:
    print(f"  错误: {e}")

print()

# 步骤 2: 知识检索（详细调试）
print("步骤 2: 知识检索...")
print(f"  查询: {context.query}")
print(f"  有 DAG: {context.odg is not None}")

try:
    # 手动执行检索逻辑
    keywords = ret_agent._extract_keywords(context.query)
    print(f"  关键词: {keywords}")
    
    # 执行完整检索
    context = ret_agent.execute(context)
    
    # 检查结果
    if context.knowledge:
        k = context.knowledge
        print(f"  知识包内容:")
        print(f"    total_docs: {k.get('total_docs')}")
        print(f"    primitives: {len(k.get('primitives', []))}")
        print(f"    examples: {len(k.get('examples', []))}")
        print(f"    constraints: {len(k.get('constraints', []))}")
        print(f"    ucr_protocols: {len(k.get('ucr_protocols', []))}")
        print(f"    keywords: {k.get('keywords')}")
    else:
        print("  没有知识包!")
        
except Exception as e:
    print(f"  错误: {e}")
    import traceback
    traceback.print_exc()

print()
print("="*60)
