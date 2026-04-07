#!/usr/bin/env python3
"""
测试 hybrid_search 详细过程
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from rag.retriever import HybridRetriever


def test_hybrid_search():
    """测试 hybrid_search 详细过程"""
    print("="*60)
    print("测试 hybrid_search")
    print("="*60)
    print()
    
    retriever = HybridRetriever()
    
    # 检查 vector_store 连接
    print(f"1. VectorStore 集合: {retriever.vector_store.collection_name}")
    print(f"2. 文档总数: {retriever.vector_store.count()}")
    print()
    
    # 测试稠密检索
    query = "PCR"
    print(f"3. 测试查询: '{query}'")
    print()
    
    try:
        # 只测试稠密检索
        from rag.embedder import Embedder
        embedder = Embedder()
        query_embedding = embedder.encode(query)
        
        print("4. 稠密检索 (vector_store.search):")
        dense_results = retriever.vector_store.search(query_embedding, top_k=5)
        print(f"   返回 {len(dense_results)} 个结果")
        for doc in dense_results:
            print(f"   - {doc.get('id')}")
        
    except Exception as e:
        print(f"   错误: {e}")
        import traceback
        traceback.print_exc()
    
    print()
    
    # 测试完整的 hybrid_search
    print("5. 完整 hybrid_search:")
    try:
        results = retriever.hybrid_search(query, top_k=5)
        print(f"   返回 {len(results)} 个结果")
        for doc in results:
            doc_id = doc.get('id', 'unknown')
            doc_type = doc.get('metadata', {}).get('type', 'unknown') if doc.get('metadata') else 'unknown'
            print(f"   - {doc_id} (type: {doc_type})")
    except Exception as e:
        print(f"   错误: {e}")
        import traceback
        traceback.print_exc()
    
    print()
    print("="*60)


if __name__ == "__main__":
    test_hybrid_search()
