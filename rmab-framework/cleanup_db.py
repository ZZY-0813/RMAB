#!/usr/bin/env python3
"""
清理数据库，只保留 UCR 协议数据
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from rag.vector_store import VectorStore


def cleanup_database():
    """清理数据库，只保留 UCR 协议"""
    print("="*60)
    print("数据库清理工具")
    print("="*60)
    print()
    
    # 连接数据库
    vs = VectorStore()
    
    # 获取所有文档
    print("1. 获取所有文档...")
    all_docs = vs.collection.get()
    
    total = len(all_docs['ids'])
    print(f"   总文档数: {total}")
    
    if total == 0:
        print("   数据库为空，无需清理")
        return
    
    # 分类统计
    type_count = {}
    ucr_ids = []
    other_ids = []
    
    for i, doc_id in enumerate(all_docs['ids']):
        metadata = all_docs['metadatas'][i] if all_docs['metadatas'] else {}
        doc_type = metadata.get('type', 'unknown') if metadata else 'unknown'
        
        type_count[doc_type] = type_count.get(doc_type, 0) + 1
        
        if doc_type == 'ucr_protocol':
            ucr_ids.append(doc_id)
        else:
            other_ids.append(doc_id)
    
    print("\n2. 文档分类统计:")
    for doc_type, count in sorted(type_count.items()):
        print(f"   {doc_type}: {count}")
    
    print(f"\n3. 将要删除:")
    print(f"   UCR协议 (保留): {len(ucr_ids)} 个")
    print(f"   其他类型 (删除): {len(other_ids)} 个")
    
    if len(other_ids) == 0:
        print("\n   已经是干净的，无需删除")
        return
    
    # 确认删除
    print(f"\n4. 确认删除 {len(other_ids)} 个非 UCR 协议文档?")
    confirm = input("   输入 'yes' 确认删除: ")
    
    if confirm.lower() != 'yes':
        print("   已取消")
        return
    
    # 执行删除
    print("\n5. 删除文档...")
    try:
        vs.collection.delete(ids=other_ids)
        print(f"   已删除 {len(other_ids)} 个文档")
        
        # 验证
        new_count = vs.count()
        print(f"\n6. 清理完成!")
        print(f"   清理前: {total} 个文档")
        print(f"   清理后: {new_count} 个文档")
        print(f"   删除: {total - new_count} 个文档")
        
    except Exception as e:
        print(f"   错误: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "="*60)


if __name__ == "__main__":
    cleanup_database()
