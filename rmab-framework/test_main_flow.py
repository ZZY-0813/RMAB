#!/usr/bin/env python3
"""
模拟 main_ucr.py 完整流程
"""

import os
os.environ['KIMI_API_KEY'] = 'dummy'

import sys
sys.path.insert(0, 'src')

from main_ucr import RMABFramework
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.console import Console

console = Console()

print("="*60)
print("模拟 main_ucr.py 流程")
print("="*60)

framework = RMABFramework()

query = "pcr"
print(f"\n查询: {query}\n")

# 模拟 generate 方法
from agents.base_agent import AgentContext
context = AgentContext(query=query, max_iterations=3)

# 迭代 1
print("--- 迭代 1 ---")
context.iteration = 0

# 需求解析
print("1. 需求解析...")
context = framework.requirement_agent.execute(context)
if context.odg:
    print(f"   DAG: {len(context.odg.nodes)} 节点")

# 知识检索（带 Progress）
print("2. 知识检索...")
with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
    task = progress.add_task("检索...", total=None)
    
    print(f"   检索前 context.query: {context.query}")
    print(f"   检索前 context.knowledge: {context.knowledge}")
    
    context = framework.retrieval_agent.execute(context)
    
    print(f"   检索后 context.knowledge: {context.knowledge is not None}")
    if context.knowledge:
        k = context.knowledge
        print(f"   total_docs: {k.get('total_docs')}")
        print(f"   primitives: {len(k.get('primitives', []))}")
        print(f"   examples: {len(k.get('examples', []))}")
        print(f"   ucr_protocols: {len(k.get('ucr_protocols', []))}")
    
    progress.remove_task(task)

print()
print("="*60)
