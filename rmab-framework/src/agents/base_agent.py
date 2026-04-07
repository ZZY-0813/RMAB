"""
Agent基类定义
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List
import logging


@dataclass
class AgentContext:
    """
    Agent上下文
    用于在多个Agent之间传递信息
    """
    query: str
    odg: Optional[Any] = None
    knowledge: Optional[Dict] = None
    biocode: Optional[str] = None
    verification_result: Optional[Dict] = None
    iteration: int = 0
    max_iterations: int = 3
    errors: List[Dict] = field(default_factory=list)
    metadata: Dict = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            "query": self.query,
            "iteration": self.iteration,
            "max_iterations": self.max_iterations,
            "has_odg": self.odg is not None,
            "has_knowledge": self.knowledge is not None,
            "has_biocode": self.biocode is not None,
            "verification_passed": self.verification_result.get("passed") if self.verification_result else None,
            "error_count": len(self.errors)
        }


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
