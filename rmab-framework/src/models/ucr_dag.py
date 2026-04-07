"""
UCR DAG数据模型

UCR (UC Riverside) 使用的DAG格式规范
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Set, Tuple
from enum import Enum
import re


class UCRNodeType(Enum):
    """UCR节点类型"""
    DISPENSE = "DISPENSE"
    MIX = "MIX"
    DILUTE = "DILUTE"
    SPLIT = "SPLIT"
    DETECT = "DETECT"
    OUTPUT = "OUTPUT"
    HEAT = "HEAT"
    COOL = "COOL"


@dataclass
class UCRNode:
    """UCR DAG节点"""
    id: int
    type: UCRNodeType
    param1: str  # 试剂名/参数1
    param2: str  # 体积/参数2
    name: str    # 节点名称
    
    def to_dag_line(self) -> str:
        """转换为DAG行格式"""
        if self.type == UCRNodeType.OUTPUT:
            # OUTPUT只有4个参数
            return f"NODE ({self.id}, {self.type.value}, {self.param1}, {self.name})"
        else:
            # 其他类型有5个参数
            return f"NODE ({self.id}, {self.type.value}, {self.param1}, {self.param2}, {self.name})"
    
    @classmethod
    def from_dag_line(cls, line: str) -> Optional['UCRNode']:
        """从DAG行解析节点"""
        # 尝试5参数格式
        match5 = re.match(r'NODE\s*\(\s*(\d+)\s*,\s*(\w+)\s*,\s*([^,]+?)\s*,\s*(\d+)\s*,\s*(\w+)\s*\)', line)
        if match5:
            return cls(
                id=int(match5.group(1)),
                type=UCRNodeType(match5.group(2)),
                param1=match5.group(3).strip(),
                param2=match5.group(4),
                name=match5.group(5)
            )
        
        # 尝试4参数格式 (OUTPUT)
        match4 = re.match(r'NODE\s*\(\s*(\d+)\s*,\s*(OUTPUT)\s*,\s*([^,]+?)\s*,\s*(\w+)\s*\)', line)
        if match4:
            return cls(
                id=int(match4.group(1)),
                type=UCRNodeType.OUTPUT,
                param1=match4.group(3).strip(),
                param2="",
                name=match4.group(4)
            )
        
        return None


@dataclass
class UCREdge:
    """UCR DAG边"""
    source: int
    target: int
    
    def to_dag_line(self) -> str:
        """转换为DAG行格式"""
        return f"EDGE ({self.source}, {self.target})"
    
    @classmethod
    def from_dag_line(cls, line: str) -> Optional['UCREdge']:
        """从DAG行解析边"""
        match = re.match(r'EDGE\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)', line)
        if match:
            return cls(source=int(match.group(1)), target=int(match.group(2)))
        return None


@dataclass
class UCRDAG:
    """UCR DAG协议"""
    name: str
    nodes: List[UCRNode] = field(default_factory=list)
    edges: List[UCREdge] = field(default_factory=list)
    description: str = ""
    
    def __post_init__(self):
        """初始化后处理"""
        # 构建邻接表
        self._adj_list: Dict[int, List[int]] = {}
        self._rev_adj_list: Dict[int, List[int]] = {}
        self._node_map: Dict[int, UCRNode] = {}
        self._rebuild_indices()
    
    def _rebuild_indices(self):
        """重建索引"""
        self._adj_list = {}
        self._rev_adj_list = {}
        self._node_map = {n.id: n for n in self.nodes}
        
        for edge in self.edges:
            if edge.source not in self._adj_list:
                self._adj_list[edge.source] = []
            self._adj_list[edge.source].append(edge.target)
            
            if edge.target not in self._rev_adj_list:
                self._rev_adj_list[edge.target] = []
            self._rev_adj_list[edge.target].append(edge.source)
    
    def add_node(self, node: UCRNode):
        """添加节点"""
        self.nodes.append(node)
        self._node_map[node.id] = node
    
    def add_edge(self, edge: UCREdge):
        """添加边"""
        self.edges.append(edge)
        # 更新邻接表
        if edge.source not in self._adj_list:
            self._adj_list[edge.source] = []
        self._adj_list[edge.source].append(edge.target)
        
        if edge.target not in self._rev_adj_list:
            self._rev_adj_list[edge.target] = []
        self._rev_adj_list[edge.target].append(edge.source)
    
    def get_node(self, node_id: int) -> Optional[UCRNode]:
        """获取节点"""
        return self._node_map.get(node_id)
    
    def get_successors(self, node_id: int) -> List[int]:
        """获取后继节点"""
        return self._adj_list.get(node_id, [])
    
    def get_predecessors(self, node_id: int) -> List[int]:
        """获取前驱节点"""
        return self._rev_adj_list.get(node_id, [])
    
    def get_roots(self) -> List[int]:
        """获取根节点（没有入边）"""
        return [n.id for n in self.nodes if not self._rev_adj_list.get(n.id, [])]
    
    def get_leaves(self) -> List[int]:
        """获取叶子节点（没有出边）"""
        return [n.id for n in self.nodes if not self._adj_list.get(n.id, [])]
    
    def topological_sort(self) -> List[int]:
        """拓扑排序"""
        in_degree = {n.id: len(self._rev_adj_list.get(n.id, [])) for n in self.nodes}
        queue = [n_id for n_id, degree in in_degree.items() if degree == 0]
        result = []
        
        while queue:
            node_id = queue.pop(0)
            result.append(node_id)
            
            for neighbor in self._adj_list.get(node_id, []):
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)
        
        # 添加未处理的节点（如果有环）
        remaining = [n.id for n in self.nodes if n.id not in result]
        result.extend(remaining)
        
        return result
    
    def validate(self) -> Tuple[bool, List[str]]:
        """验证DAG的有效性"""
        errors = []
        
        # 检查节点ID唯一性
        ids = [n.id for n in self.nodes]
        if len(ids) != len(set(ids)):
            errors.append("Duplicate node IDs found")
        
        # 检查边引用的节点是否存在
        for edge in self.edges:
            if edge.source not in self._node_map:
                errors.append(f"Edge references non-existent source node: {edge.source}")
            if edge.target not in self._node_map:
                errors.append(f"Edge references non-existent target node: {edge.target}")
        
        # 检查是否有环
        topo = self.topological_sort()
        if len(topo) != len(self.nodes):
            errors.append("Cycle detected in DAG")
        
        # 检查是否有孤立的节点
        for node in self.nodes:
            if not self._adj_list.get(node.id, []) and not self._rev_adj_list.get(node.id, []):
                if len(self.nodes) > 1:
                    errors.append(f"Isolated node: {node.id}")
        
        return len(errors) == 0, errors
    
    def to_dag_text(self) -> str:
        """转换为DAG文本格式"""
        lines = [f"// DAG Specification for {self.name}"]
        if self.description:
            lines.append(f"// {self.description}")
        lines.append(f"DAGNAME ({self.name})")
        
        # 按ID排序输出节点
        for node in sorted(self.nodes, key=lambda x: x.id):
            lines.append(node.to_dag_line())
            # 输出从该节点出发的边
            for edge in self.edges:
                if edge.source == node.id:
                    lines.append(edge.to_dag_line())
        
        return '\n'.join(lines)
    
    @classmethod
    def from_dag_text(cls, text: str, name: str = None) -> 'UCRDAG':
        """从DAG文本解析"""
        dag = cls(name=name or "Unknown")
        
        for line in text.strip().split('\n'):
            line = line.strip()
            if not line or line.startswith('//'):
                continue
            
            # 解析DAGNAME
            dagname_match = re.match(r'DAGNAME\s*\(\s*(\w+)\s*\)', line)
            if dagname_match:
                dag.name = dagname_match.group(1)
                continue
            
            # 解析NODE
            node = UCRNode.from_dag_line(line)
            if node:
                dag.add_node(node)
                continue
            
            # 解析EDGE
            edge = UCREdge.from_dag_line(line)
            if edge:
                dag.add_edge(edge)
        
        dag._rebuild_indices()
        return dag
    
    def get_statistics(self) -> Dict:
        """获取DAG统计信息"""
        node_types = {}
        for node in self.nodes:
            t = node.type.value
            node_types[t] = node_types.get(t, 0) + 1
        
        return {
            "name": self.name,
            "total_nodes": len(self.nodes),
            "total_edges": len(self.edges),
            "node_types": node_types,
            "roots": len(self.get_roots()),
            "leaves": len(self.get_leaves())
        }
    
    def __repr__(self):
        return f"UCRDAG(name={self.name}, nodes={len(self.nodes)}, edges={len(self.edges)})"
