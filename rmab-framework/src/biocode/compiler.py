"""
Biocode编译器
"""

from typing import Dict, List, Tuple, Optional, Set, Any
from dataclasses import dataclass

from ..models.odg import (
    OperationDependencyGraph, Operation, Constraint, 
    Dependency, DependencyType
)
from .parser import BiocodeParser


class SemanticError(Exception):
    """语义错误"""
    pass


@dataclass
class CompilationResult:
    """编译结果"""
    success: bool
    odg: Optional[OperationDependencyGraph]
    errors: List[str]
    warnings: List[str]
    symbol_table: Dict[str, Any]


class BiocodeCompiler:
    """
    Biocode编译器
    
    功能:
    1. 语义分析
    2. ODG构建
    3. 代码生成
    """
    
    def __init__(self):
        self.parser = BiocodeParser()
        self.symbol_table: Dict[str, Dict] = {}
        self.chip_config: Dict = {}
        
    def compile(self, biocode: str) -> CompilationResult:
        """
        编译Biocode
        
        Args:
            biocode: Biocode源代码
            
        Returns:
            编译结果
        """
        errors = []
        warnings = []
        
        try:
            # 1. 语法分析
            ast = self.parser.parse(biocode)
            
            # 2. 语义分析
            self._semantic_analysis(ast)
            
            # 3. 构建ODG
            odg = self._build_odg(ast)
            
            return CompilationResult(
                success=True,
                odg=odg,
                errors=errors,
                warnings=warnings,
                symbol_table=self.symbol_table
            )
            
        except Exception as e:
            errors.append(str(e))
            return CompilationResult(
                success=False,
                odg=None,
                errors=errors,
                warnings=warnings,
                symbol_table={}
            )
    
    def _semantic_analysis(self, ast: Dict):
        """
        语义分析
        
        Args:
            ast: 抽象语法树
        """
        # 清空符号表
        self.symbol_table = {}
        
        # 分析芯片声明
        if ast.get("chip"):
            chip = ast["chip"]
            self.chip_config = {
                "name": chip.get("name"),
                "width": chip.get("width"),
                "height": chip.get("height")
            }
        
        # 分析资源声明
        for decl in ast.get("declarations", []):
            self._analyze_declaration(decl)
        
        # 分析语句
        for stmt in ast.get("statements", []):
            self._analyze_statement(stmt)
    
    def _analyze_declaration(self, decl: Dict):
        """
        分析声明
        
        Args:
            decl: 声明节点
        """
        decl_type = decl.get("type")
        name = decl.get("name")
        
        if name in self.symbol_table:
            raise SemanticError(f"变量 '{name}' 重复声明")
        
        if decl_type == "region_decl":
            self.symbol_table[name] = {
                "type": "region",
                "location": decl.get("location")
            }
        
        elif decl_type == "module_decl":
            self.symbol_table[name] = {
                "type": "module",
                "module_type": decl.get("module_type"),
                "location": decl.get("location")
            }
        
        elif decl_type == "droplet_decl":
            self.symbol_table[name] = {
                "type": "droplet",
                "location": decl.get("location")
            }
    
    def _analyze_statement(self, stmt: Dict):
        """
        分析语句
        
        Args:
            stmt: 语句节点
        """
        stmt_type = stmt.get("type")
        
        if stmt_type == "seq_block":
            for child in stmt.get("statements", []):
                self._analyze_statement(child)
        
        elif stmt_type == "par_block":
            for child in stmt.get("statements", []):
                self._analyze_statement(child)
        
        elif stmt_type == "repeat_block":
            for child in stmt.get("statements", []):
                self._analyze_statement(child)
        
        elif stmt_type == "if_block":
            for child in stmt.get("then", []):
                self._analyze_statement(child)
            for child in stmt.get("else", []):
                self._analyze_statement(child)
        
        else:
            # 基本操作
            self._analyze_primitive_op(stmt)
    
    def _analyze_primitive_op(self, op: Dict):
        """
        分析基本操作
        
        Args:
            op: 操作节点
        """
        op_type = op.get("type")
        params = op.get("params", {})
        
        # 检查液滴变量
        droplet = params.get("droplet")
        if droplet and droplet not in self.symbol_table:
            raise SemanticError(f"液滴变量 '{droplet}' 未声明")
        
        # 检查位置
        location = params.get("location")
        if location:
            if isinstance(location, tuple):
                x, y = location
                if self.chip_config:
                    width = self.chip_config.get("width", 64)
                    height = self.chip_config.get("height", 64)
                    if x < 0 or x >= width or y < 0 or y >= height:
                        raise SemanticError(f"位置 {location} 超出芯片范围")
    
    def _build_odg(self, ast: Dict) -> OperationDependencyGraph:
        """
        从AST构建操作依赖图
        
        Args:
            ast: 抽象语法树
            
        Returns:
            操作依赖图
        """
        odg = OperationDependencyGraph()
        
        # 处理语句
        prev_op_id = None
        for stmt in ast.get("statements", []):
            new_prev = self._process_statement(stmt, odg, prev_op_id)
            if new_prev:
                prev_op_id = new_prev
        
        # 处理约束
        for constraint in ast.get("constraints", []):
            self._process_constraint(constraint, odg)
        
        return odg
    
    def _process_statement(self, stmt: Dict, odg: OperationDependencyGraph, 
                          prev_op_id: Optional[str]) -> Optional[str]:
        """
        处理语句，添加到ODG
        
        Args:
            stmt: 语句节点
            odg: 操作依赖图
            prev_op_id: 前一个操作ID
            
        Returns:
            最后一个操作ID
        """
        stmt_type = stmt.get("type")
        
        if stmt_type == "seq_block":
            last_op = prev_op_id
            for child in stmt.get("statements", []):
                last_op = self._process_statement(child, odg, last_op)
            return last_op
        
        elif stmt_type == "par_block":
            # 并行块: 所有子操作依赖同一个前驱
            last_ops = []
            for child in stmt.get("statements", []):
                op_id = self._process_statement(child, odg, prev_op_id)
                if op_id:
                    last_ops.append(op_id)
            
            # 返回最后一个 (简化处理)
            return last_ops[-1] if last_ops else prev_op_id
        
        elif stmt_type == "repeat_block":
            # 循环: 展开或创建循环结构
            count = stmt.get("count", 1)
            last_op = prev_op_id
            
            for _ in range(count):
                for child in stmt.get("statements", []):
                    last_op = self._process_statement(child, odg, last_op)
            
            return last_op
        
        elif stmt_type in ["create", "move", "split", "merge", "mix", 
                          "heat", "cool", "hold", "sense", "image", "analyze"]:
            # 基本操作
            op = Operation(
                id=f"op_{len(odg.operations)}",
                type=stmt_type,
                params=stmt.get("params", {}),
                duration=self._get_operation_duration(stmt_type)
            )
            
            odg.add_operation(op)
            
            # 添加顺序依赖
            if prev_op_id:
                odg.add_dependency(prev_op_id, op.id, DependencyType.SEQUENCE)
            
            return op.id
        
        return prev_op_id
    
    def _get_operation_duration(self, op_type: str) -> int:
        """
        获取操作持续时间
        
        Args:
            op_type: 操作类型
            
        Returns:
            持续时间 (时间单位)
        """
        duration_map = {
            "create": 1,
            "move": 2,
            "split": 2,
            "merge": 2,
            "mix": 5,
            "heat": 10,
            "cool": 10,
            "hold": 5,
            "sense": 3,
            "image": 2,
            "analyze": 5
        }
        return duration_map.get(op_type, 1)
    
    def _process_constraint(self, constraint: Dict, odg: OperationDependencyGraph):
        """
        处理约束
        
        Args:
            constraint: 约束节点
            odg: 操作依赖图
        """
        constraint_type = constraint.get("type")
        params = constraint.get("params", [])
        
        if constraint_type == "deadline":
            if params:
                odg.add_constraint(Constraint(
                    type="deadline",
                    value=params[0],
                    unit=""
                ))
        
        elif constraint_type == "after":
            if len(params) >= 2:
                # after(operation, duration)
                pass
        
        elif constraint_type == "within":
            if len(params) >= 2:
                # within(operation, duration)
                pass
    
    def generate_electrode_sequence(self, odg: OperationDependencyGraph, 
                                    schedule: Any) -> List[Dict]:
        """
        生成电极控制序列
        
        Args:
            odg: 操作依赖图
            schedule: 调度结果
            
        Returns:
            电极控制序列
        """
        sequence = []
        
        for op_id, start_time, end_time in schedule.operations:
            op = odg.get_operation(op_id)
            if not op:
                continue
            
            control = {
                "time": start_time,
                "operation": op.type,
                "duration": end_time - start_time
            }
            
            if op.type == "move":
                control["electrodes"] = self._get_move_electrodes(op)
            elif op.type == "heat":
                control["electrodes"] = self._get_heat_electrodes(op)
                control["temperature"] = op.params.get("temperature", 25)
            
            sequence.append(control)
        
        # 按时间排序
        sequence.sort(key=lambda x: x["time"])
        
        return sequence
    
    def _get_move_electrodes(self, op: Operation) -> List[Tuple[int, int]]:
        """
        获取移动操作的电极序列
        
        Args:
            op: 操作
            
        Returns:
            电极位置列表
        """
        # 简化实现
        return []
    
    def _get_heat_electrodes(self, op: Operation) -> List[Tuple[int, int]]:
        """
        获取加热操作的电极
        
        Args:
            op: 操作
            
        Returns:
            电极位置列表
        """
        location = op.params.get("location")
        if location and isinstance(location, tuple):
            x, y = location
            # 3x3加热区域
            electrodes = []
            for dx in range(-1, 2):
                for dy in range(-1, 2):
                    electrodes.append((x + dx, y + dy))
            return electrodes
        return []
