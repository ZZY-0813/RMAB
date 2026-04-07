#!/usr/bin/env python3
"""
测试 retrieval_agent_ucr 的检索功能
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from agents.retrieval_agent_ucr import RetrievalAgent
from agents.base_agent import AgentContext


def test_retrieval_ucr():
    """测试 UCR 版本检索 Agent"""
    print("="*60)
    print("  测试 retrieval_agent_ucr")
    print("="*60)
    print()
    
    agent = RetrievalAgent()
    
    # 测试查询
    test_queries = [
        "执行PCR扩增：混合tris-hcl、kcl、bovine和gelatin",
        "混合Plasma和Glucose，然后检测",
        "加热样品到95度",
    ]
    
    for query in test_queries:
        print(f"\n查询: '{query}'")
        print("-" * 60)
        
        context = AgentContext(query=query)
        context = agent.execute(context)
        
        knowledge = context.knowledge
        print(f"  关键词: {knowledge.get('keywords', [])}")
        print(f"  总文档数: {knowledge.get('total_docs', 0)}")
        print(f"  原语: {len(knowledge.get('primitives', []))}")
        print(f"  示例: {len(knowledge.get('examples', []))}")
        print(f"  约束: {len(knowledge.get('constraints', []))}")
        print(f"  UCR协议: {len(knowledge.get('ucr_protocols', []))}")
        
        # 显示具体检索到的内容
        if knowledge.get('primitives'):
            print("  原语列表:")
            for p in knowledge['primitives'][:3]:
                name = p.get('metadata', {}).get('name', p.get('id', 'unknown'))
                print(f"    - {name}")
        
        if knowledge.get('ucr_protocols'):
            print("  UCR协议列表:")
            for p in knowledge['ucr_protocols'][:3]:
                name = p.get('metadata', {}).get('name', p.get('id', 'unknown'))
                print(f"    - {name}")
    
    print("\n" + "="*60)
    print("  测试完成!")
    print("="*60)


if __name__ == "__main__":
    test_retrieval_ucr()
