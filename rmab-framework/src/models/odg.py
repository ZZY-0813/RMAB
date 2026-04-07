"""
操作依赖图 (Operation Dependency Graph)
"""

from dataclasses import dataclass, field
from typing import List, Dict, Set, Optional, Any
from enum import Enum


class DependencyType(Enum):
    """依赖类型"""
    DATA = "data"           # 数据依赖
    CONTROL = "control"     # 控制依赖
    RESOURCE = "resource"   # 资源依赖
    SEQUENCE = "sequence"   # 顺序依赖
    TEMPORAL = "temporal"   # 时序依赖


@dataclass
class Operation:
    """
    操作节点
    
    表示Biocode中的一个基本操作
    """
    id: str
    type: str
    params: Dict[str, Any] = field(default_factory=dict)
    line: int = 0
    column: int = 0
    duration: int = 1  # 执行时间
    resources: List[str] = field(default_factory=list)
    
    def __hash__(self):
        return hash(self.id)
    
    def __eq__(self, other):
        if isinstance(other, Operation):
            return self.id == other.id
        return False


@dataclass
class Dependency:
    """
    依赖边
    
    表示两个操作之间的依赖关系
    """
    source: str  # 源操作ID
    target: str  # 目标操作ID
    type: DependencyType = DependencyType.DATA
    latency: int = 0  # 延迟
    
    def __hash__(self):
        return hash((self.source, self.target))
    
    def __eq__(self, other):
        if isinstance(other, Dependency):
            return self.source == other.source and self.target == other.target
        return False


@dataclass
class Constraint:
    """
    约束
    
    表示时序或资源约束
    """
    type: str  # deadline, after, within, etc.
    value: Any
    unit: str = ""
    operation_id: Optional[str] = None
    
    def __repr__(self):
        if self.operation_id:
            return f"{self.type}({self.operation_id}, {self.value}{self.unit})"
        return f"{self.type}({self.value}{self.unit})"


class OperationDependencyGraph:
    """
    操作依赖图
    
    表示Biocode程序的操作依赖关系
    """
    
    def __init__(self):
        self.operations: List[Operation] = []
        self.dependencies: List[Dependency] = []
        self.constraints: List[Constraint] = []
        
        # 索引
        self._op_map: Dict[str, Operation] = {}
        self._adj_list: Dict[str, List[str]] = {}  # 邻接表
        self._rev_adj_list: Dict[str, List[str]] = {}  # 反向邻接表
    
    def add_operation(self, operation: Operation):
        """
        添加操作节点
        
        Args:
            operation: 操作节点
        """
        self.operations.append(operation)
        self._op_map[operation.id] = operation
        
        if operation.id not in self._adj_list:
            self._adj_list[operation.id] = []
        if operation.id not in self._rev_adj_list:
            self._rev_adj_list[operation.id] = []
    
    def add_dependency(self, source_id: str, target_id: str, 
                       dep_type: DependencyType = DependencyType.DATA,
                       latency: int = 0):
        """
        添加依赖边
        
        Args:
            source_id: 源操作ID
            target_id: 目标操作ID
            dep_type: 依赖类型
            latency: 延迟
        """
        dep = Dependency(source_id, target_id, dep_type, latency)
        self.dependencies.append(dep)
        
        # 更新邻接表
        if source_id in self._adj_list:
            self._adj_list[source_id].append(target_id)
        if target_id in self._rev_adj_list:
            self._rev_adj_list[target_id].append(source_id)
    
    def add_constraint(self, constraint: Constraint):
        """
        添加约束
        
        Args:
            constraint: 约束
        """
        self.constraints.append(constraint)
    
    def get_operation(self, op_id: str) -> Optional[Operation]:
        """
        根据ID获取操作
        
        Args:
            op_id: 操作ID
            
        Returns:
            操作节点或None
        """
        return self._op_map.get(op_id)
    
    def get_successors(self, op_id: str) -> List[str]:
        """
        获取后继操作ID列表
        
        Args:
            op_id: 操作ID
            
        Returns:
            后继操作ID列表
        """
        return self._adj_list.get(op_id, [])
    
    def get_predecessors(self, op_id: str) -> List[str]:
        """
        获取前驱操作ID列表
        
        Args:
            op_id: 操作ID
            
        Returns:
            前驱操作ID列表
        """
        return self._rev_adj_list.get(op_id, [])
    
    def has_dependency(self, source_id: str, target_id: str) -> bool:
        """
        检查是否存在依赖关系
        
        Args:
            source_id: 源操作ID
            target_id: 目标操作ID
            
        Returns:
            是否存在依赖
        """
        return target_id in self._adj_list.get(source_id, [])
    
    def get_in_degree(self, op_id: str) -> int:
        """
        获取入度
        
        Args:
            op_id: 操作ID
            
        Returns:
            入度
        """
        return len(self._rev_adj_list.get(op_id, []))
    
    def get_out_degree(self, op_id: str) -> int:
        """
        获取出度
        
        Args:
            op_id: 操作ID
            
        Returns:
            出度
        """
        return len(self._adj_list.get(op_id, []))
    
    def topological_sort(self) -> List[str]:
        """
        拓扑排序
        
        Returns:
            拓扑排序后的操作ID列表
        """
        in_degree = {op.id: self.get_in_degree(op.id) for op in self.operations}
        queue = [op_id for op_id, degree in in_degree.items() if degree == 0]
        result = []
        
        while queue:
            op_id = queue.pop(0)
            result.append(op_id)
            
            for successor in self.get_successors(op_id):
                in_degree[successor] -= 1
                if in_degree[successor] == 0:
                    queue.append(successor)
        
        if len(result) != len(self.operations):
            raise ValueError("Graph contains cycles, cannot perform topological sort")
        
        return result
    
    def find_cycles(self) -> List[List[str]]:
        """
        查找所有环
        
        Returns:
            环列表
        """
        cycles = []
        visited = set()
        rec_stack = set()
        
        def dfs(node: str, path: List[str]):
            visited.add(node)
            rec_stack.add(node)
            path.append(node)
            
            for neighbor in self.get_successors(node):
                if neighbor not in visited:
                    dfs(neighbor, path)
                elif neighbor in rec_stack:
                    # 发现环
                    cycle_start = path.index(neighbor)
                    cycle = path[cycle_start:] + [neighbor]
                    cycles.append(cycle)
            
            path.pop()
            rec_stack.remove(node)
        
        for op in self.operations:
            if op.id not in visited:
                dfs(op.id, [])
        
        return cycles
    
    def get_critical_path(self) -> List[str]:
        """
        获取关键路径
        
        Returns:
            关键路径上的操作ID列表
        """
        # 拓扑排序
        topo_order = self.topological_sort()
        
        # 动态规划计算最早开始时间
        earliest_start = {op_id: 0 for op_id in topo_order}
        
        for op_id in topo_order:
            op = self.get_operation(op_id)
            if op:
                duration = op.duration
                for successor in self.get_successors(op_id):
                    earliest_start[successor] = max(
                        earliest_start[successor],
                        earliest_start[op_id] + duration
                    )
        
        # 回溯找到关键路径
        # 简化实现: 返回最长路径
        max_length = max(earliest_start.values()) if earliest_start else 0
        critical_ops = [op_id for op_id, time in earliest_start.items() 
                       if time == max_length]
        
        return critical_ops
    
    def to_dict(self) -> Dict:
        """
        转换为字典
        
        Returns:
            字典表示
        """
        return {
            "operations": [
                {
                    "id": op.id,
                    "type": op.type,
                    "params": op.params,
                    "line": op.line,
                    "duration": op.duration
                }
                for op in self.operations
            ],
            "dependencies": [
                {
                    "source": dep.source,
                    "target": dep.target,
                    "type": dep.type.value,
                    "latency": dep.latency
                }
                for dep in self.dependencies
            ],
            "constraints": [
                {
                    "type": c.type,
                    "value": c.value,
                    "unit": c.unit,
                    "operation_id": c.operation_id
                }
                for c in self.constraints
            ]
        }
    
    def __repr__(self):
        return f"ODG(operations={len(self.operations)}, dependencies={len(self.dependencies)})"
