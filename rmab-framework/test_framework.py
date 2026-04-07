#!/usr/bin/env python3
"""
测试 RMABFramework 的检索功能
"""

import os
os.environ['KIMI_API_KEY'] = 'dummy'

import sys
sys.path.insert(0, 'src')

from main_ucr import RMABFramework

print("="*60)
print("测试 RMABFramework")
print("="*60)
print()

# 初始化框架
print("初始化框架...")
framework = RMABFramework()
print(f"  requirement_agent: {framework.requirement_agent}")
print(f"  retrieval_agent: {framework.retrieval_agent}")
print(f"  retrieval_agent.retriever: {framework.retrieval_agent.retriever}")
print()

# 测试查询
query = "pcr"
print(f"查询: {query}")
print()

# 调用 generate（简化版，捕获输出）
print("调用 generate()...")
try:
    result = framework.generate(query, verbose=False)
    
    print(f"迭代次数: {result['iterations']}")
    print(f"成功: {result['success']}")
    print(f"元数据: {result.get('metadata')}")
    
except Exception as e:
    print(f"错误: {e}")
    import traceback
    traceback.print_exc()

print()
print("="*60)
