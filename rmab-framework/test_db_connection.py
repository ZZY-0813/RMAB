#!/usr/bin/env python3
"""
测试数据库连接详情
"""

import os
import sys

print("="*60)
print("数据库连接诊断")
print("="*60)
print()

# 当前工作目录
print(f"1. 当前工作目录: {os.getcwd()}")
print(f"2. 脚本所在目录: {os.path.dirname(os.path.abspath(__file__))}")
print()

# 检查 chroma_db 路径
chroma_paths = [
    "./chroma_db",
    "../chroma_db",
    "chroma_db",
    os.path.join(os.path.dirname(__file__), "chroma_db"),
]

print("3. 检查 ChromaDB 路径:")
for path in chroma_paths:
    abs_path = os.path.abspath(path)
    exists = os.path.exists(abs_path)
    print(f"   {path}")
    print(f"   -> {abs_path}")
    print(f"   存在: {exists}")
    if exists:
        files = os.listdir(abs_path) if os.path.isdir(abs_path) else []
        print(f"   文件数: {len(files)}")
    print()

# 尝试连接数据库
print("4. 尝试连接数据库:")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

try:
    from rag.vector_store import VectorStore
    
    # 默认路径
    vs1 = VectorStore()
    print(f"   默认路径 (./chroma_db): {vs1.count()} 文档")
    print(f"   实际使用的持久化目录: {vs1.persist_dir}")
    
    # 绝对路径
    abs_db_path = os.path.join(os.path.dirname(__file__), "chroma_db")
    vs2 = VectorStore(persist_dir=abs_db_path)
    print(f"   绝对路径 ({abs_db_path}): {vs2.count()} 文档")
    
except Exception as e:
    print(f"   错误: {e}")
    import traceback
    traceback.print_exc()

print()
print("="*60)
