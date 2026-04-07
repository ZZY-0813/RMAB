#!/usr/bin/env python3
"""
从UCR框架构建知识库 (简化版 - 只生成JSON)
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
    id: int
    type: str
    param1: str
    param2: str
    name: str


@dataclass
class UCREdge:
    source: int
    target: int


@dataclass
class UCRProtocol:
    name: str
    category: str
    subcategory: str
    nodes: List[UCRNode]
    edges: List[UCREdge]
    
    def to_text(self) -> str:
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
        
        node_pattern5 = r'NODE\s*\(\s*(\d+)\s*,\s*(\w+)\s*,\s*([^,]+?)\s*,\s*(\d+)\s*,\s*(\w+)\s*\)'
        for match in re.finditer(node_pattern5, content):
            nodes.append(UCRNode(
                id=int(match.group(1)), type=match.group(2),
                param1=match.group(3).strip(), param2=match.group(4), name=match.group(5)
            ))
        
        node_pattern4 = r'NODE\s*\(\s*(\d+)\s*,\s*(OUTPUT)\s*,\s*([^,]+?)\s*,\s*(\w+)\s*\)'
        for match in re.finditer(node_pattern4, content):
            node_id = int(match.group(1))
            if not any(n.id == node_id for n in nodes):
                nodes.append(UCRNode(
                    id=node_id, type=match.group(2),
                    param1=match.group(3).strip(), param2="", name=match.group(4)
                ))
        
        edge_pattern = r'EDGE\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)'
        for match in re.finditer(edge_pattern, content):
            edges.append(UCREdge(source=int(match.group(1)), target=int(match.group(2))))
        
        return UCRProtocol(name=name, category=category, subcategory=subcategory, nodes=nodes, edges=edges) if nodes else None
    except Exception as e:
        print(f"Error parsing {filepath}: {e}")
        return None


def main():
    ucr_dir = "/mnt/okcomputer/output/MFSimStatic-master/MFSimStatic/Assays"
    output_dir = "/mnt/okcomputer/output/rmab-framework/knowledge_base/ucr"
    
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
        node_types = defaultdict(int)
        for node in protocol.nodes:
            node_types[node.type] += 1
        
        reagents = [n.param1 for n in protocol.nodes if n.type == 'DISPENSE']
        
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
        
        doc = {
            'id': f"ucr_{protocol.name}",
            'type': 'ucr_protocol',
            'name': protocol.name,
            'category': protocol.category,
            'subcategory': protocol.subcategory,
            'content': '\n'.join(content_lines),
            'node_count': len(protocol.nodes),
            'edge_count': len(protocol.edges),
            'operations': dict(node_types),
            'reagents': list(set(reagents))
        }
        
        knowledge_documents.append(doc)
    
    print(f"  Generated {len(knowledge_documents)} documents")
    
    # 保存
    os.makedirs(output_dir, exist_ok=True)
    
    json_path = os.path.join(output_dir, 'ucr_protocols.json')
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(knowledge_documents, f, indent=2, ensure_ascii=False)
    
    print(f"\n  Saved to: {json_path}")
    
    # 保存原始UCR文件
    ucr_text_dir = os.path.join(output_dir, 'ucr_text')
    os.makedirs(ucr_text_dir, exist_ok=True)
    
    for protocol in all_protocols:
        text_path = os.path.join(ucr_text_dir, f"{protocol.name}.txt")
        with open(text_path, 'w') as f:
            f.write(protocol.to_text())
    
    print(f"  UCR text files saved to: {ucr_text_dir}")
    
    print("\n" + "="*60)
    print("  UCR Knowledge Base Built Successfully!")
    print("="*60)


if __name__ == "__main__":
    main()
