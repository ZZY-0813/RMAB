#!/usr/bin/env python3
"""
UCR DMFB协议到Biocode的转换器

将UCR框架的DAG格式协议转换为Biocode DSL
"""

import os
import re
import json
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, field
from collections import defaultdict


@dataclass
class UCRNode:
    """UCR协议节点"""
    id: int
    type: str
    reagent: str
    volume: int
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
    nodes: Dict[int, UCRNode] = field(default_factory=dict)
    edges: List[UCREdge] = field(default_factory=list)
    adj_list: Dict[int, List[int]] = field(default_factory=lambda: defaultdict(list))
    rev_adj_list: Dict[int, List[int]] = field(default_factory=lambda: defaultdict(list))
    
    def add_node(self, node: UCRNode):
        """添加节点"""
        self.nodes[node.id] = node
    
    def add_edge(self, edge: UCREdge):
        """添加边"""
        self.edges.append(edge)
        self.adj_list[edge.source].append(edge.target)
        self.rev_adj_list[edge.target].append(edge.source)
    
    def get_roots(self) -> List[int]:
        """获取根节点（没有入边的节点）"""
        return [node_id for node_id in self.nodes if not self.rev_adj_list[node_id]]
    
    def get_leaves(self) -> List[int]:
        """获取叶子节点（没有出边的节点）"""
        return [node_id for node_id in self.nodes if not self.adj_list[node_id]]
    
    def topological_sort(self) -> List[int]:
        """拓扑排序（Kahn算法）"""
        in_degree = {node_id: len(self.rev_adj_list[node_id]) for node_id in self.nodes}
        queue = [node_id for node_id, degree in in_degree.items() if degree == 0]
        result = []
        
        while queue:
            node_id = queue.pop(0)
            result.append(node_id)
            
            for neighbor in self.adj_list[node_id]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)
        
        # 如果有节点未被处理，说明有环
        if len(result) != len(self.nodes):
            # 返回已处理的节点，避免无限循环
            remaining = [n for n in self.nodes if n not in result]
            result.extend(remaining)
        
        return result


class UCRToBiocodeConverter:
    """UCR到Biocode转换器"""
    
    # 试剂名称映射（清理名称）
    REAGENT_MAPPING = {
        'tris-hcl': 'Tris-HCl',
        'kcl': 'KCl',
        'bovine': 'Bovine Serum',
        'gelatin': 'Gelatin',
        'primer': 'Primer',
        'beosynucleotide': 'dNTPs',
        'amplitag': 'AmpliTaq',
        'lambda': 'Lambda DNA',
        'Plasma': 'Plasma',
        'Glucose': 'Glucose',
        'Lactate': 'Lactate',
        'Serum': 'Serum',
        'DsS': 'Sample Diluent',
        'DsB': 'Buffer Diluent',
        'DsR': 'Reagent Diluent',
        'output': 'Output',
    }
    
    def __init__(self):
        self.droplet_counter = 0
        self.droplet_map: Dict[int, str] = {}  # 节点ID -> 液滴变量名
        self.biocode_lines: List[str] = []
        self.indent_level = 0
    
    def convert(self, protocol: UCRProtocol) -> str:
        """
        将UCR协议转换为Biocode
        
        Args:
            protocol: UCR协议
            
        Returns:
            Biocode代码
        """
        self.droplet_counter = 0
        self.droplet_map = {}
        self.biocode_lines = []
        self.indent_level = 0
        
        # 生成芯片声明
        self._add_line("// Generated from UCR Protocol: " + protocol.name)
        self._add_line("// Description: " + self._get_protocol_description(protocol.name))
        self._add_line("chip dmfb {")
        self._add_line("    size = (64, 64)", 1)
        self._add_line("}")
        self._add_line("")
        
        # 生成区域声明
        self._add_line("// Define regions")
        self._add_line("region input_zone = (5, 5):(15, 15)")
        self._add_line("region reaction_zone = (25, 25):(40, 40)")
        self._add_line("region output_zone = (50, 50):(60, 60)")
        self._add_line("")
        
        # 获取拓扑排序
        topo_order = protocol.topological_sort()
        
        # 生成液滴声明（只针对DISPENSE节点）
        self._add_line("// Create droplets")
        dispense_nodes = [n for n in topo_order if protocol.nodes[n].type == 'DISPENSE']
        for node_id in dispense_nodes:
            node = protocol.nodes[node_id]
            self._generate_dispense(node)
        
        self._add_line("")
        
        # 生成操作序列
        self._add_line("// Protocol execution")
        self._add_line("seq {")
        self.indent_level += 1
        
        # 按拓扑顺序生成操作
        processed = set()
        for node_id in topo_order:
            if node_id not in processed:
                self._generate_operation(protocol, node_id, processed)
        
        self.indent_level -= 1
        self._add_line("}")
        
        return '\n'.join(self.biocode_lines)
    
    def _get_protocol_description(self, name: str) -> str:
        """获取协议描述"""
        descriptions = {
            'B1_PCR_Mix': 'PCR Mix Protocol - Sample preparation for PCR',
            'B1_PCR_Dilute': 'PCR Dilution Protocol',
            'B2_InVitro': 'In Vitro Diagnostics Protocol',
            'B3_Protein': 'Protein Analysis Protocol',
            'B4_Protein': 'Protein Split Analysis Protocol',
        }
        
        for key, desc in descriptions.items():
            if key in name:
                return desc
        
        return 'DMFB Protocol'
    
    def _generate_dispense(self, node: UCRNode):
        """生成液滴创建代码"""
        reagent_name = self.REAGENT_MAPPING.get(node.reagent, node.reagent)
        droplet_name = f"d{node.id}"
        self.droplet_map[node.id] = droplet_name
        
        self._add_line(f"// {reagent_name} ({node.volume} units)")
        self._add_line(f"droplet {droplet_name} = create(input_zone.random)")
    
    def _generate_operation(self, protocol: UCRProtocol, node_id: int, processed: set):
        """生成操作代码"""
        if node_id in processed:
            return
        
        node = protocol.nodes[node_id]
        
        # 先处理前驱节点
        for pred_id in protocol.rev_adj_list[node_id]:
            if pred_id not in processed:
                self._generate_operation(protocol, pred_id, processed)
        
        # 生成当前节点操作
        if node.type == 'MIX':
            self._generate_mix(protocol, node)
        elif node.type == 'DILUTE':
            self._generate_dilute(protocol, node)
        elif node.type == 'SPLIT':
            self._generate_split(protocol, node)
        elif node.type == 'DETECT':
            self._generate_detect(node)
        elif node.type == 'OUTPUT':
            self._generate_output(protocol, node)
        elif node.type == 'HEAT':
            self._generate_heat(node)
        elif node.type == 'COOL':
            self._generate_cool(node)
        
        processed.add(node_id)
    
    def _generate_mix(self, protocol: UCRProtocol, node: UCRNode):
        """生成混合操作"""
        # 获取输入液滴
        input_ids = protocol.rev_adj_list[node.id]
        if len(input_ids) >= 2:
            d1 = self.droplet_map.get(input_ids[0], f"d{input_ids[0]}")
            d2 = self.droplet_map.get(input_ids[1], f"d{input_ids[1]}")
            
            droplet_name = f"d{node.id}"
            self.droplet_map[node.id] = droplet_name
            
            self._add_line(f"// Mix: {node.name}")
            self._add_line(f"move({d1}, reaction_zone.center)")
            self._add_line(f"move({d2}, reaction_zone.center)")
            self._add_line(f"droplet {droplet_name} = merge({d1}, {d2}, reaction_zone.center)")
            self._add_line(f"mix({droplet_name}, 5s)")
    
    def _generate_dilute(self, protocol: UCRProtocol, node: UCRNode):
        """生成稀释操作"""
        input_ids = protocol.rev_adj_list[node.id]
        if len(input_ids) >= 2:
            d1 = self.droplet_map.get(input_ids[0], f"d{input_ids[0]}")
            d2 = self.droplet_map.get(input_ids[1], f"d{input_ids[1]}")
            
            droplet_name = f"d{node.id}"
            self.droplet_map[node.id] = droplet_name
            
            self._add_line(f"// Dilute: {node.name}")
            self._add_line(f"move({d1}, reaction_zone.center)")
            self._add_line(f"move({d2}, reaction_zone.center)")
            self._add_line(f"droplet {droplet_name} = merge({d1}, {d2}, reaction_zone.center)")
            self._add_line(f"mix({droplet_name}, 3s)")
    
    def _generate_split(self, protocol: UCRProtocol, node: UCRNode):
        """生成分裂操作"""
        input_ids = protocol.rev_adj_list[node.id]
        if input_ids:
            d = self.droplet_map.get(input_ids[0], f"d{input_ids[0]}")
            
            # 分裂产生两个输出
            outputs = protocol.adj_list[node.id]
            if len(outputs) >= 2:
                d1_name = f"d{outputs[0]}"
                d2_name = f"d{outputs[1]}"
                
                self.droplet_map[outputs[0]] = d1_name
                self.droplet_map[outputs[1]] = d2_name
                
                self._add_line(f"// Split: {node.name}")
                self._add_line(f"split({d}, reaction_zone.nearby, reaction_zone.nearby)")
    
    def _generate_detect(self, node: UCRNode):
        """生成检测操作"""
        # 检测操作通常不创建新液滴
        self._add_line(f"// Detect: {node.name}")
    
    def _generate_output(self, protocol: UCRProtocol, node: UCRNode):
        """生成输出操作"""
        # 获取输入液滴
        input_ids = protocol.rev_adj_list[node.id]
        if input_ids:
            d = self.droplet_map.get(input_ids[0], f"d{input_ids[0]}")
            self._add_line(f"// Output: {node.name}")
            self._add_line(f"move({d}, output_zone.center)")
    
    def _generate_heat(self, node: UCRNode):
        """生成加热操作"""
        pass
    
    def _generate_cool(self, node: UCRNode):
        """生成冷却操作"""
        pass
    
    def _add_line(self, line: str, extra_indent: int = 0):
        """添加一行代码"""
        indent = "    " * (self.indent_level + extra_indent)
        self.biocode_lines.append(indent + line)


def parse_ucr_file(filepath: str) -> Optional[UCRProtocol]:
    """
    解析UCR协议文件
    
    Args:
        filepath: 文件路径
        
    Returns:
        UCR协议对象或None
    """
    protocol = None
    
    try:
        with open(filepath, 'r') as f:
            content = f.read()
        
        # 解析DAGNAME
        dagname_match = re.search(r'DAGNAME\s*\(\s*(\w+)\s*\)', content)
        if dagname_match:
            protocol = UCRProtocol(dagname_match.group(1))
        else:
            # 从文件名推断名称
            basename = os.path.basename(filepath).replace('.txt', '')
            protocol = UCRProtocol(basename)
        
        # 解析所有NODE - 支持可变参数数量
        # NODE (id, type, reagent, volume, name) 或 NODE (id, type, param1, param2, name)
        node_pattern = r'NODE\s*\(\s*(\d+)\s*,\s*(\w+)\s*,\s*([^,]+?)\s*,\s*([^,]+?)\s*,\s*(\w+)\s*\)'
        for match in re.finditer(node_pattern, content):
            node = UCRNode(
                id=int(match.group(1)),
                type=match.group(2),
                reagent=match.group(3).strip(),
                volume=int(match.group(4)) if match.group(4).strip().isdigit() else 10,
                name=match.group(5)
            )
            protocol.add_node(node)
        
        # 解析所有EDGE
        edge_pattern = r'EDGE\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)'
        for match in re.finditer(edge_pattern, content):
            edge = UCREdge(
                source=int(match.group(1)),
                target=int(match.group(2))
            )
            protocol.add_edge(edge)
        
        return protocol
    
    except Exception as e:
        print(f"Error parsing {filepath}: {e}")
        return None


def convert_all_ucr_protocols(input_dir: str, output_dir: str):
    """
    转换所有UCR协议
    
    Args:
        input_dir: UCR协议文件目录
        output_dir: 输出Biocode目录
    """
    os.makedirs(output_dir, exist_ok=True)
    
    converter = UCRToBiocodeConverter()
    converted = []
    failed = []
    
    # 只处理Assays目录下的协议文件
    assay_dirs = ['B1', 'B2', 'B3', 'B4', 'B5', 'Testing']
    
    for subdir in assay_dirs:
        subdir_path = os.path.join(input_dir, subdir)
        if not os.path.exists(subdir_path):
            continue
        
        for root, dirs, files in os.walk(subdir_path):
            for filename in files:
                if filename.endswith('.txt'):
                    filepath = os.path.join(root, filename)
                    
                    try:
                        # 解析UCR协议
                        protocol = parse_ucr_file(filepath)
                        
                        if protocol and protocol.nodes:
                            # 转换为Biocode
                            biocode = converter.convert(protocol)
                            
                            # 保存
                            output_filename = protocol.name + '.biocode'
                            output_path = os.path.join(output_dir, output_filename)
                            
                            with open(output_path, 'w') as f:
                                f.write(biocode)
                            
                            converted.append({
                                'name': protocol.name,
                                'source': filepath,
                                'output': output_path,
                                'nodes': len(protocol.nodes),
                                'edges': len(protocol.edges)
                            })
                            
                            print(f"✓ Converted: {protocol.name} ({len(protocol.nodes)} nodes, {len(protocol.edges)} edges)")
                        else:
                            failed.append({'file': filepath, 'reason': 'No nodes found'})
                    
                    except Exception as e:
                        failed.append({'file': filepath, 'reason': str(e)})
                        print(f"✗ Failed: {filepath} - {e}")
    
    # 保存转换报告
    report = {
        'converted': converted,
        'failed': failed,
        'total_converted': len(converted),
        'total_failed': len(failed)
    }
    
    report_path = os.path.join(output_dir, 'conversion_report.json')
    with open(report_path, 'w') as f:
        json.dump(report, f, indent=2)
    
    print(f"\n{'='*60}")
    print(f"Conversion complete!")
    print(f"Total protocols converted: {len(converted)}")
    print(f"Total failed: {len(failed)}")
    print(f"Output directory: {output_dir}")
    print(f"Report saved to: {report_path}")
    
    return report


def main():
    """主函数"""
    import sys
    
    # 默认路径
    input_dir = "/mnt/okcomputer/output/MFSimStatic-master/MFSimStatic/Assays"
    output_dir = "/mnt/okcomputer/output/rmab-framework/knowledge_base/ucr_converted"
    
    # 如果提供了命令行参数
    if len(sys.argv) >= 2:
        input_dir = sys.argv[1]
    if len(sys.argv) >= 3:
        output_dir = sys.argv[2]
    
    print("="*60)
    print("  UCR to Biocode Converter")
    print("="*60)
    print(f"Input directory: {input_dir}")
    print(f"Output directory: {output_dir}")
    print()
    
    convert_all_ucr_protocols(input_dir, output_dir)


if __name__ == "__main__":
    main()
