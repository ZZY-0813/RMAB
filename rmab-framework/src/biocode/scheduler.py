"""
Biocode调度器
分层调度策略
"""

from typing import List, Dict, Tuple, Set, Optional
from dataclasses import dataclass, field
import heapq

from ..models.odg import OperationDependencyGraph, Operation, DependencyType


@dataclass
class Schedule:
    """调度结果"""
    operations: List[Tuple[str, int, int]] = field(default_factory=list)
    length: int = 0
    resource_utilization: float = 0.0
    
    def add_operation(self, op_id: str, start: int, end: int):
        """添加调度操作"""
        self.operations.append((op_id, start, end))
    
    def get_operation_time(self, op_id: str) -> Optional[Tuple[int, int]]:
        """获取操作时间"""
        for oid, start, end in self.operations:
            if oid == op_id:
                return (start, end)
        return None


@dataclass
class Resource:
    """资源"""
    id: str
    type: str
    location: Tuple[int, int]
    available_at: int = 0
    
    def is_available(self, time: int) -> bool:
        """检查资源在指定时间是否可用"""
        return self.available_at <= time


class Scheduler:
    """
    分层调度器
    
    采用分层调度策略:
    1. 高层调度: 生成粗粒度调度草图
    2. 低层调度: 改进列表调度算法
    3. 路径规划: A*算法规划液滴路径
    """
    
    def __init__(self, chip_width: int = 64, chip_height: int = 64):
        """
        初始化调度器
        
        Args:
            chip_width: 芯片宽度
            chip_height: 芯片高度
        """
        self.chip_width = chip_width
        self.chip_height = chip_height
        self.resources: Dict[str, Resource] = {}
        
        # 初始化资源
        self._init_resources()
    
    def _init_resources(self):
        """初始化资源"""
        # 加热器
        for i in range(4):
            self.resources[f"heater_{i}"] = Resource(
                id=f"heater_{i}",
                type="heater",
                location=(10 + i * 15, 30)
            )
        
        # 检测器
        for i in range(2):
            self.resources[f"detector_{i}"] = Resource(
                id=f"detector_{i}",
                type="detector",
                location=(20 + i * 20, 50)
            )
        
        # 混合器
        for i in range(2):
            self.resources[f"mixer_{i}"] = Resource(
                id=f"mixer_{i}",
                type="mixer",
                location=(30, 10 + i * 20)
            )
    
    def schedule(self, odg: OperationDependencyGraph) -> Schedule:
        """
        主调度函数
        
        Args:
            odg: 操作依赖图
            
        Returns:
            调度结果
        """
        # 1. 高层调度: 生成粗粒度调度草图
        high_level_schedule = self._high_level_schedule(odg)
        
        # 2. 低层调度: 改进列表调度
        schedule = self._low_level_schedule(odg, high_level_schedule)
        
        # 3. 路径规划 (可选)
        # schedule = self._path_planning(schedule, odg)
        
        return schedule
    
    def _high_level_schedule(self, odg: OperationDependencyGraph) -> Dict:
        """
        高层调度
        
        生成粗粒度调度草图，包括:
        - 操作优先级
        - 资源预留
        
        Args:
            odg: 操作依赖图
            
        Returns:
            高层调度信息
        """
        # 计算操作优先级
        priorities = self._calculate_priorities(odg)
        
        # 资源预留
        resource_allocation = self._allocate_resources_high_level(odg)
        
        return {
            "priorities": priorities,
            "resource_allocation": resource_allocation
        }
    
    def _calculate_priorities(self, odg: OperationDependencyGraph) -> Dict[str, float]:
        """
        计算操作优先级
        
        优先级 = 0.6 * 关键路径贡献 + 0.4 * 资源竞争程度
        
        Args:
            odg: 操作依赖图
            
        Returns:
            操作ID到优先级的映射
        """
        # 计算关键路径长度
        cp_length = self._critical_path_length(odg)
        
        priorities = {}
        
        for op in odg.operations:
            # 关键路径贡献
            cp_contrib = self._cp_contribution(op, odg, cp_length)
            
            # 资源竞争程度
            resource_competition = self._resource_competition(op, odg)
            
            # 综合优先级
            priorities[op.id] = 0.6 * cp_contrib + 0.4 * resource_competition
        
        return priorities
    
    def _critical_path_length(self, odg: OperationDependencyGraph) -> int:
        """
        计算关键路径长度
        
        Args:
            odg: 操作依赖图
            
        Returns:
            关键路径长度
        """
        memo = {}
        
        def longest_path(op_id: str) -> int:
            if op_id in memo:
                return memo[op_id]
            
            op = odg.get_operation(op_id)
            duration = op.duration if op else 1
            
            successors = odg.get_successors(op_id)
            if not successors:
                memo[op_id] = duration
            else:
                memo[op_id] = duration + max(longest_path(s) for s in successors)
            
            return memo[op_id]
        
        # 找到最长路径
        max_length = 0
        for op in odg.operations:
            if not odg.get_predecessors(op.id):  # 起始节点
                max_length = max(max_length, longest_path(op.id))
        
        return max_length
    
    def _cp_contribution(self, op: Operation, odg: OperationDependencyGraph, 
                         cp_length: int) -> float:
        """
        计算关键路径贡献
        
        Args:
            op: 操作
            odg: 操作依赖图
            cp_length: 关键路径长度
            
        Returns:
            贡献度 (0-1)
        """
        # 计算从该操作开始的最长路径
        memo = {}
        
        def path_length(op_id: str) -> int:
            if op_id in memo:
                return memo[op_id]
            
            operation = odg.get_operation(op_id)
            duration = operation.duration if operation else 1
            
            successors = odg.get_successors(op_id)
            if not successors:
                memo[op_id] = duration
            else:
                memo[op_id] = duration + max(path_length(s) for s in successors)
            
            return memo[op_id]
        
        op_path_length = path_length(op.id)
        
        # 贡献度 = 该操作所在路径长度 / 关键路径长度
        return op_path_length / cp_length if cp_length > 0 else 0
    
    def _resource_competition(self, op: Operation, odg: OperationDependencyGraph) -> float:
        """
        计算资源竞争程度
        
        Args:
            op: 操作
            odg: 操作依赖图
            
        Returns:
            竞争程度 (0-1)
        """
        # 统计相同类型操作的数量
        same_type_ops = [o for o in odg.operations if o.type == op.type]
        
        # 竞争程度 = 相同类型操作数 / 总操作数
        return len(same_type_ops) / len(odg.operations) if odg.operations else 0
    
    def _allocate_resources_high_level(self, odg: OperationDependencyGraph) -> Dict[str, str]:
        """
        高层资源分配
        
        Args:
            odg: 操作依赖图
            
        Returns:
            操作ID到资源ID的映射
        """
        allocation = {}
        
        for op in odg.operations:
            # 根据操作类型分配资源
            if op.type in ["heat", "cool", "hold"]:
                # 分配加热器
                for res_id, res in self.resources.items():
                    if res.type == "heater":
                        allocation[op.id] = res_id
                        break
            
            elif op.type in ["sense", "image", "analyze"]:
                # 分配检测器
                for res_id, res in self.resources.items():
                    if res.type == "detector":
                        allocation[op.id] = res_id
                        break
            
            elif op.type == "mix":
                # 分配混合器
                for res_id, res in self.resources.items():
                    if res.type == "mixer":
                        allocation[op.id] = res_id
                        break
        
        return allocation
    
    def _low_level_schedule(self, odg: OperationDependencyGraph, 
                           high_level: Dict) -> Schedule:
        """
        低层调度: 改进列表调度
        
        Args:
            odg: 操作依赖图
            high_level: 高层调度信息
            
        Returns:
            调度结果
        """
        schedule = Schedule()
        priorities = high_level["priorities"]
        
        # 重置资源状态
        for res in self.resources.values():
            res.available_at = 0
        
        # 就绪列表
        ready_list = self._get_initial_ready_ops(odg)
        scheduled = set()
        current_time = 0
        
        while ready_list:
            # 按优先级排序
            ready_list.sort(key=lambda op: priorities.get(op.id, 0), reverse=True)
            
            # 尝试调度就绪操作
            scheduled_this_cycle = []
            
            for op in ready_list[:]:
                if self._can_schedule(op, current_time):
                    # 分配资源
                    resource = self._allocate_resource(op, current_time)
                    
                    if resource:
                        end_time = current_time + op.duration
                        schedule.add_operation(op.id, current_time, end_time)
                        
                        # 更新资源可用时间
                        resource.available_at = end_time
                        
                        scheduled.add(op.id)
                        scheduled_this_cycle.append(op)
                        ready_list.remove(op)
            
            # 更新就绪列表
            if scheduled_this_cycle:
                for op_id in scheduled:
                    successors = odg.get_successors(op_id)
                    for succ_id in successors:
                        if succ_id not in scheduled and self._is_ready(succ_id, scheduled, odg):
                            succ_op = odg.get_operation(succ_id)
                            if succ_op and succ_op not in ready_list:
                                ready_list.append(succ_op)
            
            # 推进时间
            if not scheduled_this_cycle:
                current_time += 1
            else:
                # 跳到下一个资源可用时间
                available_times = [r.available_at for r in self.resources.values()]
                current_time = min(available_times) if available_times else current_time + 1
        
        # 计算调度指标
        if schedule.operations:
            schedule.length = max(end for _, _, end in schedule.operations)
            total_resource_time = sum(end - start for _, start, end in schedule.operations)
            schedule.resource_utilization = total_resource_time / (schedule.length * len(self.resources))
        
        return schedule
    
    def _get_initial_ready_ops(self, odg: OperationDependencyGraph) -> List[Operation]:
        """
        获取初始就绪操作
        
        Args:
            odg: 操作依赖图
            
        Returns:
            就绪操作列表
        """
        ready = []
        for op in odg.operations:
            if not odg.get_predecessors(op.id):
                ready.append(op)
        return ready
    
    def _is_ready(self, op_id: str, scheduled: Set[str], 
                  odg: OperationDependencyGraph) -> bool:
        """
        检查操作是否就绪
        
        Args:
            op_id: 操作ID
            scheduled: 已调度操作集合
            odg: 操作依赖图
            
        Returns:
            是否就绪
        """
        predecessors = odg.get_predecessors(op_id)
        return all(p in scheduled for p in predecessors)
    
    def _can_schedule(self, op: Operation, current_time: int) -> bool:
        """
        检查操作是否可以在当前时间调度
        
        Args:
            op: 操作
            current_time: 当前时间
            
        Returns:
            是否可以调度
        """
        # 检查是否有可用资源
        available_resources = self._get_available_resources(op, current_time)
        return len(available_resources) > 0
    
    def _get_available_resources(self, op: Operation, current_time: int) -> List[Resource]:
        """
        获取可用资源
        
        Args:
            op: 操作
            current_time: 当前时间
            
        Returns:
            可用资源列表
        """
        # 根据操作类型确定需要的资源类型
        if op.type in ["heat", "cool", "hold"]:
            resource_type = "heater"
        elif op.type in ["sense", "image", "analyze"]:
            resource_type = "detector"
        elif op.type == "mix":
            resource_type = "mixer"
        else:
            return []  # 不需要特殊资源
        
        return [r for r in self.resources.values() 
                if r.type == resource_type and r.is_available(current_time)]
    
    def _allocate_resource(self, op: Operation, current_time: int) -> Optional[Resource]:
        """
        为操作分配资源
        
        Args:
            op: 操作
            current_time: 当前时间
            
        Returns:
            分配的资源或None
        """
        available = self._get_available_resources(op, current_time)
        
        if available:
            # 选择最早可用的资源
            return min(available, key=lambda r: r.available_at)
        
        return None
    
    def _path_planning(self, schedule: Schedule, odg: OperationDependencyGraph) -> Schedule:
        """
        路径规划
        
        Args:
            schedule: 调度结果
            odg: 操作依赖图
            
        Returns:
            更新后的调度结果
        """
        # 这里可以集成Router进行路径规划
        # 简化实现: 直接返回原调度
        return schedule
