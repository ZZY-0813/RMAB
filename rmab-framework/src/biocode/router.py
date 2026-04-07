"""
液滴路径规划器
基于A*算法
"""

from typing import List, Tuple, Set, Dict, Optional
import heapq
from dataclasses import dataclass, field


@dataclass
class Node:
    """A*搜索节点"""
    position: Tuple[int, int]
    g: float = 0  # 从起点到当前节点的代价
    h: float = 0  # 启发函数值 (到目标的估计代价)
    parent: Optional['Node'] = None
    time: int = 0  # 到达时间
    
    @property
    def f(self) -> float:
        """总代价"""
        return self.g + self.h
    
    def __lt__(self, other):
        return self.f < other.f
    
    def __eq__(self, other):
        if isinstance(other, Node):
            return self.position == other.position and self.time == other.time
        return False
    
    def __hash__(self):
        return hash((self.position, self.time))


class Router:
    """
    液滴路径规划器
    
    基于A*算法，支持:
    - 动态障碍物
    - 时间维度规划
    - 多液滴协调
    """
    
    def __init__(self, width: int = 64, height: int = 64):
        """
        初始化路径规划器
        
        Args:
            width: 芯片宽度
            height: 芯片高度
        """
        self.width = width
        self.height = height
        
        # 静态障碍物 (永久占用)
        self.obstacles: Set[Tuple[int, int]] = set()
        
        # 动态预留 (时间->位置集合)
        self.reserved: Dict[int, Set[Tuple[int, int]]] = {}
        
        # 液滴位置 (液滴ID->位置)
        self.droplet_positions: Dict[str, Tuple[int, int]] = {}
    
    def find_path(self, 
                  start: Tuple[int, int], 
                  goal: Tuple[int, int],
                  droplet_id: str = None,
                  start_time: int = 0,
                  max_time: int = 1000) -> List[Tuple[int, int]]:
        """
        A*路径规划
        
        Args:
            start: 起点
            goal: 终点
            droplet_id: 液滴ID (用于避免与其他液滴冲突)
            start_time: 开始时间
            max_time: 最大时间
            
        Returns:
            路径 (位置列表)
        """
        # 检查起点和终点
        if not self._is_valid(start):
            raise ValueError(f"Invalid start position: {start}")
        if not self._is_valid(goal):
            raise ValueError(f"Invalid goal position: {goal}")
        
        # 起点等于终点
        if start == goal:
            return [start]
        
        # A*搜索
        open_set = []
        closed_set: Set[Tuple[Tuple[int, int], int]] = set()
        
        start_node = Node(start, time=start_time)
        start_node.h = self._heuristic(start, goal)
        heapq.heappush(open_set, start_node)
        
        while open_set:
            current = heapq.heappop(open_set)
            
            # 检查是否到达目标
            if current.position == goal:
                return self._reconstruct_path(current)
            
            # 添加到关闭集合
            closed_set.add((current.position, current.time))
            
            # 检查时间限制
            if current.time >= max_time:
                continue
            
            # 扩展邻居
            for neighbor_pos in self._get_neighbors(current.position):
                next_time = current.time + 1
                
                # 检查是否已访问
                if (neighbor_pos, next_time) in closed_set:
                    continue
                
                # 检查是否被占用
                if self._is_blocked(neighbor_pos, next_time, droplet_id):
                    continue
                
                # 创建邻居节点
                neighbor = Node(
                    position=neighbor_pos,
                    g=current.g + 1,
                    h=self._heuristic(neighbor_pos, goal),
                    parent=current,
                    time=next_time
                )
                
                # 检查是否已在open_set中
                existing = None
                for node in open_set:
                    if node.position == neighbor_pos and node.time == next_time:
                        existing = node
                        break
                
                if existing and existing.g <= neighbor.g:
                    continue
                
                heapq.heappush(open_set, neighbor)
        
        # 未找到路径
        return []
    
    def find_paths_multi(self, 
                        tasks: List[Tuple[str, Tuple[int, int], Tuple[int, int], int]]) -> Dict[str, List[Tuple[int, int]]]:
        """
        多液滴路径规划
        
        Args:
            tasks: 任务列表，每个任务为 (droplet_id, start, goal, start_time)
            
        Returns:
            液滴ID到路径的映射
        """
        paths = {}
        
        # 按开始时间排序
        sorted_tasks = sorted(tasks, key=lambda x: x[3])
        
        for droplet_id, start, goal, start_time in sorted_tasks:
            # 规划路径
            path = self.find_path(start, goal, droplet_id, start_time)
            
            if path:
                paths[droplet_id] = path
                
                # 预留路径
                self.reserve_path(path, start_time)
                
                # 更新液滴位置
                self.droplet_positions[droplet_id] = goal
            else:
                paths[droplet_id] = []
        
        return paths
    
    def _heuristic(self, pos: Tuple[int, int], goal: Tuple[int, int]) -> float:
        """
        启发函数 (曼哈顿距离)
        
        Args:
            pos: 当前位置
            goal: 目标位置
            
        Returns:
            估计代价
        """
        return abs(pos[0] - goal[0]) + abs(pos[1] - goal[1])
    
    def _get_neighbors(self, pos: Tuple[int, int]) -> List[Tuple[int, int]]:
        """
        获取邻居位置 (4连通)
        
        Args:
            pos: 当前位置
            
        Returns:
            邻居位置列表
        """
        directions = [(0, 1), (0, -1), (1, 0), (-1, 0)]
        neighbors = []
        
        for dx, dy in directions:
            nx, ny = pos[0] + dx, pos[1] + dy
            if self._is_valid((nx, ny)):
                neighbors.append((nx, ny))
        
        return neighbors
    
    def _is_valid(self, pos: Tuple[int, int]) -> bool:
        """
        检查位置是否有效
        
        Args:
            pos: 位置
            
        Returns:
            是否有效
        """
        x, y = pos
        return 0 <= x < self.width and 0 <= y < self.height
    
    def _is_blocked(self, pos: Tuple[int, int], time: int, 
                   droplet_id: str = None) -> bool:
        """
        检查位置在指定时间是否被占用
        
        Args:
            pos: 位置
            time: 时间
            droplet_id: 当前液滴ID (避免将自己视为障碍物)
            
        Returns:
            是否被占用
        """
        # 检查静态障碍物
        if pos in self.obstacles:
            return True
        
        # 检查动态预留
        if time in self.reserved and pos in self.reserved[time]:
            return True
        
        # 检查其他液滴位置
        for did, dpos in self.droplet_positions.items():
            if did != droplet_id and dpos == pos:
                return True
        
        return False
    
    def _reconstruct_path(self, node: Node) -> List[Tuple[int, int]]:
        """
        重建路径
        
        Args:
            node: 目标节点
            
        Returns:
            路径 (从起点到终点)
        """
        path = []
        current = node
        
        while current:
            path.append(current.position)
            current = current.parent
        
        return path[::-1]
    
    def reserve_path(self, path: List[Tuple[int, int]], start_time: int):
        """
        预留路径
        
        Args:
            path: 路径
            start_time: 开始时间
        """
        for i, pos in enumerate(path):
            time = start_time + i
            if time not in self.reserved:
                self.reserved[time] = set()
            self.reserved[time].add(pos)
    
    def add_obstacle(self, pos: Tuple[int, int]):
        """
        添加静态障碍物
        
        Args:
            pos: 障碍物位置
        """
        self.obstacles.add(pos)
    
    def remove_obstacle(self, pos: Tuple[int, int]):
        """
        移除静态障碍物
        
        Args:
            pos: 障碍物位置
        """
        self.obstacles.discard(pos)
    
    def clear_reservations(self):
        """清除所有动态预留"""
        self.reserved.clear()
    
    def update_droplet_position(self, droplet_id: str, pos: Tuple[int, int]):
        """
        更新液滴位置
        
        Args:
            droplet_id: 液滴ID
            pos: 新位置
        """
        self.droplet_positions[droplet_id] = pos
    
    def remove_droplet(self, droplet_id: str):
        """
        移除液滴
        
        Args:
            droplet_id: 液滴ID
        """
        if droplet_id in self.droplet_positions:
            del self.droplet_positions[droplet_id]
    
    def find_k_shortest_paths(self, 
                             start: Tuple[int, int], 
                             goal: Tuple[int, int],
                             k: int = 3,
                             start_time: int = 0) -> List[List[Tuple[int, int]]]:
        """
        查找K条最短路径 (Yen算法简化版)
        
        Args:
            start: 起点
            goal: 终点
            k: 路径数量
            start_time: 开始时间
            
        Returns:
            K条路径
        """
        paths = []
        
        # 第一条最短路径
        first_path = self.find_path(start, goal, start_time=start_time)
        if not first_path:
            return []
        
        paths.append(first_path)
        
        # 查找更多路径
        candidates = []
        
        for i in range(len(first_path) - 1):
            # 临时阻塞一条边
            blocked_pos = first_path[i]
            self.add_obstacle(blocked_pos)
            
            # 重新规划
            new_path = self.find_path(start, goal, start_time=start_time)
            if new_path and new_path not in paths:
                candidates.append(new_path)
            
            # 恢复
            self.remove_obstacle(blocked_pos)
        
        # 选择K-1条候选路径
        candidates.sort(key=len)
        paths.extend(candidates[:k-1])
        
        return paths[:k]
