#!/usr/bin/env python3
"""
从UCR框架构建知识库

解析UCR的DAG格式协议，转换为知识库文档
"""

import re
import os
import sys
import json
from collections import defaultdict
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class UCRNode:
    """UCR协议节点"""
    id: int
    type: str
    param1: str
    param2: str
    name: str


@dataclass
class UCREdge:
    """UCR协议边"""
    source: int
    target: int


@dataclass
class UCRProtocol:
    """UCR协议"""
    name: str
    category: str
    subcategory: str
    nodes: List[UCRNode]
    edges: List[UCREdge]
    filename: str = ""  # 添加文件字段确保ID唯一性
    
    def to_text(self) -> str:
        """转换为UCR文本格式"""
        lines = [f"DAGNAME ({self.name})"]
        for node in sorted(self.nodes, key=lambda x: x.id):
            if node.type == 'DISPENSE':
                lines.append(f"NODE ({node.id}, {node.type}, {node.param1}, {node.param2}, {node.name})")
            elif node.type in ['MIX', 'DILUTE', 'SPLIT']:
                lines.append(f"NODE ({node.id}, {node.type}, {node.param1}, {node.param2}, {node.name})")
            elif node.type == 'OUTPUT':
                lines.append(f"NODE ({node.id}, {node.type}, {node.param1}, {node.name})")
            else:
                lines.append(f"NODE ({node.id}, {node.type}, {node.param1}, {node.param2}, {node.name})")
            for edge in self.edges:
                if edge.source == node.id:
                    lines.append(f"EDGE ({edge.source}, {edge.target})")
        return '\n'.join(lines)


def parse_ucr_protocol(filepath: str) -> Optional[UCRProtocol]:
    """解析UCR协议文件"""
    try:
        with open(filepath, 'r') as f:
            content = f.read()
        
        parts = filepath.split('/')
        category = parts[-3] if len(parts) >= 3 else 'Unknown'
        subcategory = parts[-2] if len(parts) >= 2 else 'Unknown'
        
        dagname_match = re.search(r'DAGNAME\s*\(\s*(\w+)\s*\)', content)
        name = dagname_match.group(1) if dagname_match else os.path.basename(filepath).replace('.txt', '')
        
        nodes = []
        edges = []
        
        # 5参数格式
        node_pattern5 = r'NODE\s*\(\s*(\d+)\s*,\s*(\w+)\s*,\s*([^,]+?)\s*,\s*(\d+)\s*,\s*(\w+)\s*\)'
        for match in re.finditer(node_pattern5, content):
            nodes.append(UCRNode(
                id=int(match.group(1)), type=match.group(2),
                param1=match.group(3).strip(), param2=match.group(4), name=match.group(5)
            ))
        
        # 4参数格式 (OUTPUT)
        node_pattern4 = r'NODE\s*\(\s*(\d+)\s*,\s*(OUTPUT)\s*,\s*([^,]+?)\s*,\s*(\w+)\s*\)'
        for match in re.finditer(node_pattern4, content):
            node_id = int(match.group(1))
            if not any(n.id == node_id for n in nodes):
                nodes.append(UCRNode(
                    id=node_id, type=match.group(2),
                    param1=match.group(3).strip(), param2="", name=match.group(4)
                ))
        
        # 解析EDGE
        edge_pattern = r'EDGE\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)'
        for match in re.finditer(edge_pattern, content):
            edges.append(UCREdge(source=int(match.group(1)), target=int(match.group(2))))
        
        filename = os.path.basename(filepath).replace('.txt', '')
        return UCRProtocol(name=name, category=category, subcategory=subcategory, nodes=nodes, edges=edges, filename=filename) if nodes else None
    except Exception as e:
        print(f"Error parsing {filepath}: {e}")
        return None


def build_ucr_knowledge_base(ucr_dir: str, output_dir: str):
    """构建UCR知识库"""
    print("="*60)
    print("  Building UCR Knowledge Base")
    print("="*60)
    print()
    
    # 解析所有协议
    print("Parsing UCR protocols...")
    all_protocols = []
    
    for root, dirs, files in os.walk(ucr_dir):
        for filename in files:
            if filename.endswith('.txt'):
                filepath = os.path.join(root, filename)
                protocol = parse_ucr_protocol(filepath)
                if protocol:
                    all_protocols.append(protocol)
    
    print(f"  Parsed {len(all_protocols)} protocols")
    
    # 按类别统计
    categories = defaultdict(int)
    for p in all_protocols:
        categories[p.category] += 1
    
    print("\nProtocols by category:")
    for cat, count in sorted(categories.items()):
        print(f"  {cat}: {count}")
    
    # 转换为知识库文档
    print("\nConverting to knowledge documents...")
    knowledge_documents = []
    
    for protocol in all_protocols:
        # 统计操作类型
        node_types = defaultdict(int)
        for node in protocol.nodes:
            node_types[node.type] += 1
        
        # 获取试剂列表
        reagents = [n.param1 for n in protocol.nodes if n.type == 'DISPENSE']
        
        # 构建文档内容
        content_lines = [
            f"// UCR Protocol: {protocol.name}",
            f"// Category: {protocol.category}/{protocol.subcategory}",
            f"// Description: This protocol contains {len(protocol.nodes)} operations and {len(protocol.edges)} dependencies",
            "//",
            "// Operation breakdown:"
        ]
        
        for op_type, count in sorted(node_types.items(), key=lambda x: -x[1]):
            content_lines.append(f"//   - {op_type}: {count} operations")
        
        if reagents:
            content_lines.append(f"//")
            content_lines.append(f"// Reagents used: {', '.join(set(reagents))}")
        
        content_lines.append("//")
        content_lines.append("// Original UCR DAG Specification:")
        content_lines.append(protocol.to_text())
        
        content = '\n'.join(content_lines)
        
        # 创建知识库文档 - 使用文件名确保ID唯一性
        doc = {
            'id': f"ucr_{protocol.filename}",
            'type': 'ucr_protocol',
            'name': protocol.name,
            'category': protocol.category,
            'subcategory': protocol.subcategory,
            'content': content,
            'node_count': len(protocol.nodes),
            'edge_count': len(protocol.edges),
            'operations': dict(node_types),
            'reagents': list(set(reagents))
        }
        
        knowledge_documents.append(doc)
    
    print(f"  Generated {len(knowledge_documents)} documents")
    
    # 保存JSON备份
    os.makedirs(output_dir, exist_ok=True)
    
    # 保存所有文档
    json_path = os.path.join(output_dir, 'ucr_protocols.json')
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(knowledge_documents, f, indent=2, ensure_ascii=False)
    
    print(f"\n  Saved to: {json_path}")
    
    # 保存原始UCR文件副本
    ucr_text_dir = os.path.join(output_dir, 'ucr_text')
    os.makedirs(ucr_text_dir, exist_ok=True)
    
    for protocol in all_protocols:
        text_path = os.path.join(ucr_text_dir, f"{protocol.name}.txt")
        with open(text_path, 'w') as f:
            f.write(protocol.to_text())
    
    print(f"  UCR text files saved to: {ucr_text_dir}")
    
    # 尝试生成嵌入并存入向量数据库
    print("\nGenerating embeddings...")
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
        from rag.embedder import Embedder
        from rag.vector_store import VectorStore
        
        embedder = Embedder()
        
        for i, doc in enumerate(knowledge_documents):
            if i % 10 == 0:
                print(f"  Processing {i}/{len(knowledge_documents)}...")
            doc['embedding'] = embedder.encode(doc['content'])
        
        print(f"  Generated {len(knowledge_documents)} embeddings")
        
        # 存入向量数据库
        print("\nStoring to vector database...")
        vector_store = VectorStore(collection_name="biocode_kb")
        vector_store.add_documents(knowledge_documents)
        vector_store.persist()
        
        count = vector_store.count()
        print(f"  Stored {count} documents")
        
    except Exception as e:
        print(f"  Warning: Could not generate embeddings: {e}")
        print("  You can run this step later after installing dependencies")
    
    print("\n" + "="*60)
    print("  UCR Knowledge Base Built Successfully!")
    print("="*60)
    print(f"\nSummary:")
    print(f"  - Total protocols: {len(knowledge_documents)}")
    print(f"  - JSON backup: {json_path}")
    print(f"  - UCR text files: {ucr_text_dir}")
    
    return knowledge_documents


def main():
    """主函数"""
    import sys
    
    # 默认路径 - 使用本地已有的 UCR 文件
    script_dir = os.path.dirname(os.path.abspath(__file__))
    ucr_dir = os.path.join(script_dir, '..', 'knowledge_base', 'ucr', 'ucr_original')
    output_dir = os.path.join(script_dir, '..', 'knowledge_base', 'ucr')
    
    # 命令行参数
    if len(sys.argv) >= 2:
        ucr_dir = sys.argv[1]
    if len(sys.argv) >= 3:
        output_dir = sys.argv[2]
    
    # 转换为绝对路径
    ucr_dir = os.path.abspath(ucr_dir)
    output_dir = os.path.abspath(output_dir)
    
    print(f"UCR directory: {ucr_dir}")
    print(f"Output directory: {output_dir}")
    print()
    
    build_ucr_knowledge_base(ucr_dir, output_dir)


if __name__ == "__main__":
    main()
