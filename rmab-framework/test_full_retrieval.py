#!/usr/bin/env python3
"""
模拟 main_ucr.py 的完整检索流程
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from agents.retrieval_agent_ucr import RetrievalAgent
from agents.base_agent import AgentContext


def test_full_retrieval():
    """测试完整检索流程"""
    print("="*60)
    print("模拟 main_ucr.py 检索流程")
    print("="*60)
    print()
    
    # 创建 Agent
    agent = RetrievalAgent()
    
    # 模拟 main_ucr.py 的示例查询
    test_queries = [
        "执行PCR扩增：混合tris-hcl、kcl、bovine和gelatin",
        "混合Plasma和Glucose，然后检测",
    ]
    
    for query in test_queries:
        print(f"\n查询: {query}")
        print("-" * 60)
        
        # 创建 context（模拟 main_ucr.py）
        context = AgentContext(query=query)
        
        # 执行检索
        try:
            result_context = agent.execute(context)
            
            # 检查结果
            knowledge = result_context.knowledge
            print(f"检索完成!")
            print(f"  关键词: {knowledge.get('keywords', [])}")
            print(f"  总文档数: {knowledge.get('total_docs', 0)}")
            print(f"  原语: {len(knowledge.get('primitives', []))}")
            print(f"  示例: {len(knowledge.get('examples', []))}")
            print(f"  约束: {len(knowledge.get('constraints', []))}")
            print(f"  UCR协议: {len(knowledge.get('ucr_protocols', []))}")
            
            # 详细列出检索到的文档
            if knowledge.get('primitives'):
                print("  原语详情:")
                for p in knowledge['primitives'][:3]:
                    meta = p.get('metadata', {}) or {}
                    print(f"    - {meta.get('name', p.get('id'))}")
            
            if knowledge.get('ucr_protocols'):
                print("  UCR协议详情:")
                for p in knowledge['ucr_protocols'][:3]:
                    meta = p.get('metadata', {}) or {}
                    print(f"    - {meta.get('name', p.get('id'))}")
                    
        except Exception as e:
            print(f"错误: {e}")
            import traceback
            traceback.print_exc()
    
    print()
    print("="*60)


if __name__ == "__main__":
    test_full_retrieval()
