"""
Agent上下文管理模块 - 新架构核心
支持三层决策体系的状态追踪和错误路由
"""

from enum import Enum, auto
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field


class Layer(Enum):
    """
    三层决策体系的层级标识
    """
    PLANNING = "planning"           # 规划层：理解+检索
    EXECUTION = "execution"         # 执行层：生成+语法校验
    VERIFICATION = "verification"   # 验证层：逻辑验证
    
    def __repr__(self):
        return f"Layer.{self.name}"


class ErrorType(Enum):
    """
    错误类型分类，决定回溯路径
    """
    # ===== 小循环错误（执行层内部解决）=====
    SYNTAX_ERROR = "syntax_error"           # 语法错误（括号不匹配等）
    FORMAT_ERROR = "format_error"           # 格式错误（缩进、换行等）
    STRUCTURE_ERROR = "structure_error"     # 结构错误（节点ID不连续等）
    
    # ===== 大循环错误（回到规划层重新理解）=====
    UNDERSTANDING_MISMATCH = "understanding_mismatch"   # 理解偏差
    KNOWLEDGE_CONFLICT = "knowledge_conflict"           # 知识冲突
    BIOLOGIC_INVALID = "biologic_invalid"               # 生物逻辑错误
    COMPLETENESS_ISSUE = "completeness_issue"           # 完整性问题
    
    def __repr__(self):
        return f"ErrorType.{self.name}"


@dataclass
class LayerState:
    """
    单个层级的状态记录
    追踪该层的尝试次数和错误历史
    """
    attempt_count: int = 0              # 已尝试次数
    max_attempts: int = 3               # 最大允许尝试次数
    last_error: Optional[ErrorType] = None  # 最后一次错误类型
    status: str = "pending"             # pending/running/completed/failed
    
    def reset(self):
        """重置状态计数器"""
        self.attempt_count = 0
        self.last_error = None
        self.status = "pending"
    
    def can_retry(self) -> bool:
        """检查是否还能继续尝试"""
        return self.attempt_count < self.max_attempts
    
    def __repr__(self):
        return f"LayerState({self.status}, {self.attempt_count}/{self.max_attempts})"


@dataclass
class RoutingRule:
    """
    错误路由规则
    定义某种错误类型应该跳转到哪个层级处理
    """
    error_type: ErrorType
    target_layer: Layer              # 应该回到哪一层
    clear_deeper_layers: bool = True  # 是否清空更深层的缓存数据
    preserve_attempt_count: bool = False  # 是否保留目标层的尝试计数
    
    def __repr__(self):
        return f"RoutingRule({self.error_type.value} -> {self.target_layer.value})"


@dataclass
class AgentContext:
    """
    Agent上下文对象 - 新架构核心
    
    功能升级：
    1. 基础数据存储（保留原有功能）
    2. 层级状态追踪（新增）
    3. 错误路由决策（新增）
    4. 执行路径记录（新增）
    """
    
    # ============================================================
    # 基础数据（原有功能保留）
    # ============================================================
    query: str                                  # 原始用户查询
    odg: Optional[Any] = None                   # 操作依赖图（Planning输出）
    knowledge: Optional[Dict] = None            # 知识包（检索结果）
    biocode: Optional[str] = None               # 生成的代码（Execution输出）
    verification_result: Optional[Dict] = None  # 验证结果（Verification输出）
    errors: List[Dict] = field(default_factory=list)  # 累积的错误列表
    metadata: Dict = field(default_factory=dict)      # 元数据（扩展用）
    
    iteration: int = 0                          # 当前迭代次数（大循环）
    max_iterations: int = 3                     # 最大迭代次数
    
    # ============================================================
    # 新增：层级状态管理
    # ============================================================
    current_layer: Layer = Layer.PLANNING       # 当前所在层级
    
    # 每层的状态记录（小循环计数器）
    layer_states: Dict[Layer, LayerState] = field(default_factory=lambda: {
        layer: LayerState(max_attempts=3) for layer in Layer
    })
    
    # 层级输出缓存（支持回溯时不清空）
    layer_outputs: Dict[Layer, Any] = field(default_factory=dict)
    
    # ============================================================
    # 新增：错误路由系统
    # ============================================================
    error_history: List[Dict] = field(default_factory=list)  # 错误历史记录
    
    # 预定义的路由规则表（核心决策逻辑）
    routing_table: Dict[ErrorType, RoutingRule] = field(default_factory=lambda: {
        # ===== 小循环：执行层内部解决 =====
        ErrorType.SYNTAX_ERROR: RoutingRule(
            error_type=ErrorType.SYNTAX_ERROR,
            target_layer=Layer.EXECUTION,
            clear_deeper_layers=False,      # 不清空，只是重试
            preserve_attempt_count=True     # 保留计数，继续累加
        ),
        ErrorType.FORMAT_ERROR: RoutingRule(
            error_type=ErrorType.FORMAT_ERROR,
            target_layer=Layer.EXECUTION,
            clear_deeper_layers=False,
            preserve_attempt_count=True
        ),
        ErrorType.STRUCTURE_ERROR: RoutingRule(
            error_type=ErrorType.STRUCTURE_ERROR,
            target_layer=Layer.EXECUTION,
            clear_deeper_layers=False,
            preserve_attempt_count=True
        ),
        
        # ===== 大循环：回到规划层重新理解 =====
        ErrorType.UNDERSTANDING_MISMATCH: RoutingRule(
            error_type=ErrorType.UNDERSTANDING_MISMATCH,
            target_layer=Layer.PLANNING,
            clear_deeper_layers=True,       # 清空执行层和验证层缓存
            preserve_attempt_count=False    # 规划层计数+1
        ),
        ErrorType.KNOWLEDGE_CONFLICT: RoutingRule(
            error_type=ErrorType.KNOWLEDGE_CONFLICT,
            target_layer=Layer.PLANNING,
            clear_deeper_layers=True,
            preserve_attempt_count=False
        ),
        ErrorType.BIOLOGIC_INVALID: RoutingRule(
            error_type=ErrorType.BIOLOGIC_INVALID,
            target_layer=Layer.PLANNING,
            clear_deeper_layers=True,
            preserve_attempt_count=False
        ),
        ErrorType.COMPLETENESS_ISSUE: RoutingRule(
            error_type=ErrorType.COMPLETENESS_ISSUE,
            target_layer=Layer.PLANNING,
            clear_deeper_layers=True,
            preserve_attempt_count=False
        ),
    })
    
    # ============================================================
    # 方法：层级流转控制
    # ============================================================
    def enter_layer(self, layer: Layer):
        """
        进入某一层
        自动增加该层的尝试计数，更新状态
        """
        self.current_layer = layer
        self.layer_states[layer].status = "running"
        self.layer_states[layer].attempt_count += 1
        
        # 记录到元数据（便于调试）
        key = f"enter_{layer.value}_attempt_{self.layer_states[layer].attempt_count}"
        self.metadata[key] = {
            "iteration": self.iteration,
            "timestamp": self._get_timestamp()
        }
    
    def exit_layer(self, layer: Layer, success: bool = True):
        """
        退出某一层
        保存该层的输出到缓存
        """
        state = self.layer_states[layer]
        state.status = "completed" if success else "failed"
        
        # 保存该层输出到缓存
        output = self._get_layer_output(layer)
        if output:
            self.layer_outputs[layer] = output
    
    def handle_error(self, error_type: ErrorType, error_detail: str = "") -> Layer:
        """
        处理错误，返回应该跳转到的目标层
        这是路由决策的核心方法
        
        Args:
            error_type: 错误类型
            error_detail: 错误详情描述
            
        Returns:
            应该跳转到的目标层
        """
        # 记录错误历史
        error_record = {
            "layer": self.current_layer,
            "type": error_type,
            "detail": error_detail,
            "attempt": self.layer_states[self.current_layer].attempt_count,
            "iteration": self.iteration
        }
        self.error_history.append(error_record)
        
        # 更新当前层状态
        self.layer_states[self.current_layer].last_error = error_type
        
        # 查询路由表
        rule = self.routing_table.get(error_type)
        if not rule:
            # 默认回到规划层（最安全的回退）
            print(f"[警告] 未知的错误类型 {error_type}，默认回到规划层")
            rule = self.routing_table[ErrorType.UNDERSTANDING_MISMATCH]
        
        # 执行路由决策
        target_layer = rule.target_layer
        
        # 清空深层缓存（如果需要）
        if rule.clear_deeper_layers:
            self._clear_deeper_layers(target_layer)
        
        # 重置或保留目标层计数
        if not rule.preserve_attempt_count:
            # 大循环：目标层重新计数
            self.layer_states[target_layer].reset()
        
        # 记录路由决策
        self.metadata["last_routing"] = {
            "from": self.current_layer.value,
            "to": target_layer.value,
            "error": error_type.value,
            "clear_cache": rule.clear_deeper_layers,
            "preserve_count": rule.preserve_attempt_count
        }
        
        return target_layer
    
    def can_retry_in_layer(self, layer: Optional[Layer] = None) -> bool:
        """
        检查是否还能在当前层继续尝试（小循环）
        
        Args:
            layer: 指定层，默认当前层
            
        Returns:
            是否还能重试
        """
        if layer is None:
            layer = self.current_layer
        return self.layer_states[layer].can_retry()
    
    def should_go_to_next_layer(self) -> bool:
        """
        检查是否可以进入下一层
        条件：当前层已完成且成功
        """
        state = self.layer_states[self.current_layer]
        return state.status == "completed"
    
    def get_execution_path(self) -> List[str]:
        """
        获取执行路径（用于调试和日志）
        格式：layer[attempt]: error_type
        """
        path = []
        for error in self.error_history:
            layer_str = error['layer'].value
            attempt = error['attempt']
            error_type = error['type'].value
            path.append(f"{layer_str}[{attempt}]: {error_type}")
        return path
    
    def get_summary(self) -> Dict:
        """
        获取上下文摘要信息
        """
        return {
            "query": self.query[:50] + "..." if len(self.query) > 50 else self.query,
            "current_layer": self.current_layer.value,
            "iteration": self.iteration,
            "layer_attempts": {
                layer.value: state.attempt_count 
                for layer, state in self.layer_states.items()
            },
            "error_count": len(self.error_history),
            "execution_path": " -> ".join(self.get_execution_path())
        }
    
    # ============================================================
    # 私有辅助方法
    # ============================================================
    def _get_layer_output(self, layer: Layer) -> Any:
        """获取某层的输出数据"""
        if layer == Layer.PLANNING:
            return {
                "odg": self.odg,
                "knowledge": self.knowledge
            }
        elif layer == Layer.EXECUTION:
            return {"biocode": self.biocode}
        elif layer == Layer.VERIFICATION:
            return {"verification_result": self.verification_result}
        return None
    
    def _clear_deeper_layers(self, target_layer: Layer):
        """
        清空比目标层更深的缓存
        层级顺序：PLANNING < EXECUTION < VERIFICATION
        """
        layer_order = [Layer.PLANNING, Layer.EXECUTION, Layer.VERIFICATION]
        
        if target_layer not in layer_order:
            return
            
        target_idx = layer_order.index(target_layer)
        
        for i, layer in enumerate(layer_order):
            if i > target_idx:  # 比目标层更深
                # 清空该层缓存
                self.layer_outputs.pop(layer, None)
                
                # 清空该层数据
                if layer == Layer.EXECUTION:
                    self.biocode = None
                elif layer == Layer.VERIFICATION:
                    self.verification_result = None
                
                # 重置该层状态
                self.layer_states[layer].reset()
                
                # 记录清理操作
                key = f"cleared_{layer.value}"
                self.metadata[key] = f"cleared_by_routing_to_{target_layer.value}"
    
    def _get_timestamp(self) -> str:
        """获取当前时间戳"""
        from datetime import datetime
        return datetime.now().isoformat()
    
    def __repr__(self):
        return f"AgentContext(layer={self.current_layer.value}, iter={self.iteration}, errors={len(self.error_history)})"
