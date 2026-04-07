#!/usr/bin/env python3
"""
快速构建UCR知识库（跳过超大文件）
"""

import os
import sys
import json
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from rag.embedder import Embedder
from rag.vector_store import VectorStore


def build_ucr_kb_fast():
    """快速构建UCR知识库"""
    print("="*60)
    print("  快速构建UCR知识库")
    print("="*60)
    print()
    
    # 加载已生成的JSON
    ucr_dir = os.path.join(os.path.dirname(__file__), '..', 'knowledge_base', 'ucr')
    json_path = os.path.join(ucr_dir, 'ucr_protocols.json')
    
    if not os.path.exists(json_path):
        print(f"错误: 找不到 {json_path}")
        print("请先运行 build_ucr_knowledge_base.py 生成JSON文件")
        return
    
    with open(json_path, 'r', encoding='utf-8') as f:
        knowledge_documents = json.load(f)
    
    print(f"加载了 {len(knowledge_documents)} 个UCR协议")
    
    # 过滤掉超大内容（超过100KB）的文档
    small_docs = []
    large_docs = []
    
    for doc in knowledge_documents:
        content_size = len(doc.get('content', ''))
        if content_size > 100000:  # 100KB
            large_docs.append((doc['id'], content_size))
        else:
            small_docs.append(doc)
    
    print(f"\n小文件 (<100KB): {len(small_docs)} 个")
    print(f"大文件 (>=100KB): {len(large_docs)} 个")
    
    if large_docs:
        print("\n跳过的超大文件:")
        for doc_id, size in large_docs[:5]:
            print(f"  - {doc_id}: {size/1024:.1f} KB")
        if len(large_docs) > 5:
            print(f"  ... 还有 {len(large_docs)-5} 个")
    
    # 处理元数据（将dict转为字符串）
    print("\n处理元数据...")
    for doc in small_docs:
        if 'operations' in doc and isinstance(doc['operations'], dict):
            doc['operations'] = json.dumps(doc['operations'])
        if 'reagents' in doc and isinstance(doc['reagents'], list):
            doc['reagents'] = ','.join(doc['reagents'])
    
    # 生成嵌入
    print("\n生成嵌入向量...")
    embedder = Embedder()
    
    for i, doc in enumerate(small_docs):
        if i % 5 == 0:
            print(f"  处理中... {i}/{len(small_docs)}")
        doc['embedding'] = embedder.encode(doc['content'])
    
    print(f"  完成: {len(small_docs)} 个文档")
    
    # 存入向量数据库
    print("\n存储到向量数据库...")
    vector_store = VectorStore(collection_name="biocode_kb")
    
    # 检查是否已有UCR数据
    current_count = vector_store.count()
    print(f"  当前数据库有 {current_count} 个文档")
    
    vector_store.add_documents(small_docs)
    
    final_count = vector_store.count()
    print(f"  存储完成，现在有 {final_count} 个文档")
    print(f"  新增: {final_count - current_count} 个UCR协议")
    
    print("\n" + "="*60)
    print("  UCR知识库构建完成!")
    print("="*60)


if __name__ == "__main__":
    build_ucr_kb_fast()
