#!/usr/bin/env python3
"""
测试检索功能
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from rag.retriever import HybridRetriever


def test_retrieval():
    """测试检索"""
    print("="*60)
    print("  测试检索功能")
    print("="*60)
    print()
    
    retriever = HybridRetriever()
    
    # 测试查询
    test_queries = [
        "PCR",
        "Protein",
        "heat",
        "MIX",
    ]
    
    for query in test_queries:
        print(f"\n查询: '{query}'")
        print("-" * 40)
        
        try:
            results = retriever.hybrid_search(query, top_k=3)
            print(f"  检索到 {len(results)} 个结果:")
            
            for i, doc in enumerate(results, 1):
                doc_type = doc.get('type', 'unknown')
                doc_id = doc.get('id', 'unknown')
                name = doc.get('name', '')
                print(f"    {i}. [{doc_type}] {doc_id}")
                if name:
                    print(f"       名称: {name}")
        except Exception as e:
            print(f"  错误: {e}")
    
    print("\n" + "="*60)
    print("  测试完成!")
    print("="*60)


if __name__ == "__main__":
    test_retrieval()
