"""
Agent基类定义
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
import logging

# 从新的上下文模块导入
try:
    from ..models.context import AgentContext, Layer, ErrorType
except ImportError:
    # 绝对导入回退
    import sys
    import os
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from models.context import AgentContext, Layer, ErrorType


class BaseAgent(ABC):
    """
    Agent基类
    所有Agent的抽象基类
    """
    
    def __init__(self, name: str, llm_model: str = "gpt-4"):
        self.name = name
        self.llm_model = llm_model
        self.logger = logging.getLogger(f"RMAB.{name}")
        
    @abstractmethod
    def execute(self, context: AgentContext) -> AgentContext:
        """
        执行Agent任务
        
        Args:
            context: 当前上下文
            
        Returns:
            更新后的上下文
        """
        pass
    
    def log(self, message: str, level: str = "info"):
        """记录日志"""
        full_message = f"[{self.name}] {message}"
        if level == "info":
            self.logger.info(full_message)
        elif level == "warning":
            self.logger.warning(full_message)
        elif level == "error":
            self.logger.error(full_message)
        elif level == "debug":
            self.logger.debug(full_message)
    
    def log_error(self, error: Exception, context: str = ""):
        """记录错误"""
        self.logger.error(f"[{self.name}] Error in {context}: {str(error)}")
    
    def validate_context(self, context: AgentContext, required_fields: List[str]) -> bool:
        """
        验证上下文是否包含必需字段
        
        Args:
            context: 待验证的上下文
            required_fields: 必需字段列表
            
        Returns:
            是否验证通过
        """
        for field in required_fields:
            if field == "odg" and context.odg is None:
                self.log_error(ValueError(f"Missing required field: {field}"), "context validation")
                return False
            elif field == "knowledge" and context.knowledge is None:
                self.log_error(ValueError(f"Missing required field: {field}"), "context validation")
                return False
            elif field == "biocode" and context.biocode is None:
                self.log_error(ValueError(f"Missing required field: {field}"), "context validation")
                return False
        return True
    
    def get_current_layer(self, context: AgentContext) -> Layer:
        """
        获取当前所在的层级
        方便Agent知道自己属于哪一层
        """
        return context.current_layer
    
    def enter_layer(self, context: AgentContext, layer: Layer):
        """
        辅助方法：进入某一层
        自动更新上下文状态
        """
        context.enter_layer(layer)
        self.log(f"Enter layer: {layer.value}, attempt: {context.layer_states[layer].attempt_count}")
    
    def exit_layer(self, context: AgentContext, layer: Layer, success: bool = True):
        """
        辅助方法：退出某一层
        自动保存输出并更新状态
        """
        context.exit_layer(layer, success)
        status = "success" if success else "failed"
        self.log(f"Exit layer: {layer.value} with {status}")
    
    def handle_error(self, context: AgentContext, error_type: ErrorType, detail: str = "") -> Layer:
        """
        辅助方法：处理错误并获取跳转目标层
        
        Args:
            context: 当前上下文
            error_type: 错误类型
            detail: 错误详情
            
        Returns:
            应该跳转到的目标层
        """
        target_layer = context.handle_error(error_type, detail)
        self.log(f"Error {error_type.value} in {context.current_layer.value} -> route to {target_layer.value}")
        return target_layer
    
    def can_retry(self, context: AgentContext) -> bool:
        """
        辅助方法：检查是否还能在当前层重试
        """
        can = context.can_retry_in_layer()
        current = context.current_layer
        attempts = context.layer_states[current].attempt_count
        max_attempts = context.layer_states[current].max_attempts
        self.log(f"Can retry in {current.value}: {can} ({attempts}/{max_attempts})")
        return can
