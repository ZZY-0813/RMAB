#!/usr/bin/env python3
"""
精确模拟 main_ucr.py 的执行
"""

import os
os.environ['KIMI_API_KEY'] = 'dummy'

import sys
sys.path.insert(0, 'src')

# 先检查数据库
from rag.vector_store import VectorStore
vs = VectorStore()
print(f"1. 全局检查 - 数据库文档数: {vs.count()}")

# 模拟 main() 函数
from main_ucr import RMABFramework
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

console = Console()

print("\n2. 初始化 RMABFramework...")
framework = RMABFramework()

# 检查初始化后的数据库连接
print(f"3. framework.retrieval_agent.retriever.vector_store.count() = {framework.retrieval_agent.retriever.vector_store.count()}")

# 模拟 generate 方法
query = "pcr"
print(f"\n4. 查询: {query}")

from agents.base_agent import AgentContext
context = AgentContext(query=query, max_iterations=3)
context.iteration = 0

# 模拟迭代 1
print("\n5. --- 迭代 1 ---")

# 需求解析
print("   步骤1: 需求解析...")
try:
    context = framework.requirement_agent.execute(context)
    if context.odg:
        print(f"   DAG: {len(context.odg.nodes)} 节点, {len(context.odg.edges)} 边")
except Exception as e:
    print(f"   需求解析错误: {e}")

# 知识检索 - 精确模拟 main_ucr.py
print("   步骤2: 知识检索...")
print(f"   检索前 context.query = {context.query}")

# 使用 Progress 上下文管理器（这是关键！）
with Progress(
    SpinnerColumn(),
    TextColumn("[progress.description]{task.description}"),
    console=console,
    transient=True  # 关键参数！
) as progress:
    
    task = progress.add_task("[cyan]知识检索...", total=None)
    
    # 这里调用 retrieval_agent
    print(f"   在Progress内，调用 retrieval_agent.execute 前...")
    
    # 直接检查 agent 的数据库
    agent_db_count = framework.retrieval_agent.retriever.vector_store.count()
    print(f"   agent数据库文档数: {agent_db_count}")
    
    # 执行检索
    context = framework.retrieval_agent.execute(context)
    
    print(f"   调用 retrieval_agent.execute 后...")
    print(f"   context.knowledge = {context.knowledge is not None}")
    if context.knowledge:
        print(f"   total_docs = {context.knowledge.get('total_docs')}")
    
    progress.remove_task(task)

print(f"\n6. Progress结束后:")
if context.knowledge:
    k = context.knowledge
    print(f"   total_docs: {k.get('total_docs')}")
    print(f"   primitives: {len(k.get('primitives', []))}")
    print(f"   examples: {len(k.get('examples', []))}")
    print(f"   ucr_protocols: {len(k.get('ucr_protocols', []))}")

print("\n" + "="*60)
