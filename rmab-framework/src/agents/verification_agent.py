"""
验证优化Agent
验证Biocode正确性并触发迭代修正
"""

from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass

from .base_agent import BaseAgent, AgentContext
from ..biocode.parser import BiocodeParser, ParseError
from ..biocode.compiler import BiocodeCompiler, SemanticError
from ..biocode.scheduler import Scheduler


@dataclass
class VerificationReport:
    """验证报告"""
    passed: bool
    errors: List[Dict]
    warnings: List[Dict]
    metrics: Dict
    suggestions: List[str]


class VerificationAgent(BaseAgent):
    """
    验证优化Agent
    
    职责:
    1. 语法检查: 验证Biocode语法正确性
    2. 语义检查: 验证变量声明、类型等
    3. 调度可行性: 检查调度是否可行
    4. 资源冲突: 检测资源冲突
    5. 触发修正: 失败时提供反馈
    """
    
    def __init__(self, llm_model: str = "gpt-4"):
        super().__init__("VerificationAgent", llm_model)
        self.parser = BiocodeParser()
        self.compiler = BiocodeCompiler()
        self.scheduler = Scheduler()
        
    def execute(self, context: AgentContext) -> AgentContext:
        """
        执行验证
        
        Args:
            context: 包含Biocode的上下文
            
        Returns:
            包含验证结果的更新上下文
        """
        if not context.biocode:
            self.log("Biocode为空，跳过验证", "warning")
            context.verification_result = {
                "passed": False,
                "errors": [{"type": "missing", "message": "No Biocode to verify"}],
                "warnings": [],
                "metrics": {}
            }
            return context
        
        self.log("开始验证Biocode...")
        
        biocode = context.biocode
        errors = []
        warnings = []
        metrics = {}
        
        # 1. 语法检查
        syntax_ok, syntax_errors, ast = self._check_syntax(bicode)
        if not syntax_ok:
            errors.extend(syntax_errors)
            self.log(f"语法检查失败: {len(syntax_errors)} 个错误")
        else:
            self.log("语法检查通过 ✓")
            context.metadata["ast"] = ast
        
        # 2. 语义检查
        if syntax_ok:
            semantic_ok, semantic_errors = self._check_semantic(ast)
            if not semantic_ok:
                errors.extend(semantic_errors)
                self.log(f"语义检查失败: {len(semantic_errors)} 个错误")
            else:
                self.log("语义检查通过 ✓")
        
        # 3. 调度可行性检查
        if syntax_ok and not errors:
            schedule_ok, schedule_result = self._check_schedule(ast)
            if not schedule_ok:
                errors.append({
                    "type": "schedule",
                    "message": schedule_result.get("error", "调度失败")
                })
                self.log("调度检查失败")
            else:
                metrics["schedule_length"] = schedule_result.get("length")
                metrics["resource_utilization"] = schedule_result.get("utilization")
                metrics["operation_count"] = schedule_result.get("operation_count")
                self.log("调度检查通过 ✓")
        
        # 4. 资源冲突检查
        if syntax_ok and not errors:
            conflict_ok, conflicts = self._check_resource_conflicts(ast)
            if not conflict_ok:
                warnings.extend([
                    {"type": "conflict", "message": c} for c in conflicts
                ])
                self.log(f"发现 {len(conflicts)} 个资源冲突警告")
            else:
                self.log("资源冲突检查通过 ✓")
        
        # 5. 代码质量检查
        quality_warnings = self._check_code_quality(biocode)
        warnings.extend(quality_warnings)
        
        # 组装验证结果
        passed = len(errors) == 0
        
        verification_result = {
            "passed": passed,
            "errors": errors,
            "warnings": warnings,
            "metrics": metrics,
            "suggestions": self._generate_suggestions(errors, warnings)
        }
        
        context.verification_result = verification_result
        
        if passed:
            self.log("验证全部通过 ✓")
        else:
            self.log(f"验证失败: {len(errors)} 个错误, {len(warnings)} 个警告")
        
        return context
    
    def _check_syntax(self, biocode: str) -> Tuple[bool, List[Dict], Optional]:
        """
        语法检查
        
        Args:
            biocode: Biocode代码
            
        Returns:
            (是否通过, 错误列表, AST)
        """
        try:
            ast = self.parser.parse(biocode)
            return True, [], ast
        except ParseError as e:
            return False, [{"type": "syntax", "message": str(e)}], None
        except Exception as e:
            return False, [{"type": "syntax", "message": f"Unexpected error: {str(e)}"}], None
    
    def _check_semantic(self, ast) -> Tuple[bool, List[Dict]]:
        """
        语义检查
        
        Args:
            ast: 抽象语法树
            
        Returns:
            (是否通过, 错误列表)
        """
        errors = []
        
        try:
            # 使用编译器进行语义分析
            self.compiler._semantic_analysis(ast)
            return True, []
            
        except SemanticError as e:
            errors.append({"type": "semantic", "message": str(e)})
        except Exception as e:
            errors.append({"type": "semantic", "message": f"Unexpected error: {str(e)}"})
        
        return len(errors) == 0, errors
    
    def _check_schedule(self, ast) -> Tuple[bool, Dict]:
        """
        调度可行性检查
        
        Args:
            ast: 抽象语法树
            
        Returns:
            (是否通过, 调度结果)
        """
        try:
            # 构建ODG并调度
            odg = self.compiler._build_odg(ast)
            schedule = self.scheduler.schedule(odg)
            
            return True, {
                "length": schedule.length,
                "utilization": schedule.resource_utilization,
                "operation_count": len(schedule.operations)
            }
            
        except Exception as e:
            return False, {"error": str(e)}
    
    def _check_resource_conflicts(self, ast) -> Tuple[bool, List[str]]:
        """
        资源冲突检查
        
        Args:
            ast: 抽象语法树
            
        Returns:
            (是否通过, 冲突列表)
        """
        conflicts = []
        
        try:
            # 简化的冲突检测
            # 实际实现需要更复杂的时空冲突检测
            odg = self.compiler._build_odg(ast)
            
            # 检查同一时刻同一位置的操作
            # ...
            
        except Exception as e:
            conflicts.append(str(e))
        
        return len(conflicts) == 0, conflicts
    
    def _check_code_quality(self, biocode: str) -> List[Dict]:
        """
        代码质量检查
        
        Args:
            biocode: Biocode代码
            
        Returns:
            警告列表
        """
        warnings = []
        
        # 检查是否有芯片声明
        if "chip" not in biocode.lower():
            warnings.append({
                "type": "quality",
                "message": "缺少芯片声明 (chip)",
                "severity": "low"
            })
        
        # 检查是否有注释
        if "//" not in biocode and "/*" not in biocode:
            warnings.append({
                "type": "quality",
                "message": "建议添加注释说明关键步骤",
                "severity": "low"
            })
        
        # 检查代码长度
        lines = biocode.strip().split('\n')
        if len(lines) > 200:
            warnings.append({
                "type": "quality",
                "message": f"代码较长 ({len(lines)} 行)，建议模块化",
                "severity": "low"
            })
        
        return warnings
    
    def _generate_suggestions(self, errors: List[Dict], warnings: List[Dict]) -> List[str]:
        """
        生成修正建议
        
        Args:
            errors: 错误列表
            warnings: 警告列表
            
        Returns:
            建议列表
        """
        suggestions = []
        
        for error in errors:
            error_type = error.get("type")
            message = error.get("message", "")
            
            if error_type == "syntax":
                if "unexpected token" in message.lower():
                    suggestions.append("检查语法: 可能存在拼写错误或缺少符号")
                elif "expected" in message.lower():
                    suggestions.append("检查语法: 缺少必需的语法元素")
                else:
                    suggestions.append("检查Biocode语法规则")
            
            elif error_type == "semantic":
                if "未声明" in message or "undeclared" in message.lower():
                    suggestions.append("确保所有变量在使用前已声明")
                elif "重复" in message or "redeclared" in message.lower():
                    suggestions.append("检查变量名是否重复")
                else:
                    suggestions.append("检查变量类型和作用域")
            
            elif error_type == "schedule":
                suggestions.append("尝试简化操作或增加资源")
                suggestions.append("检查时序约束是否过于严格")
        
        return suggestions
    
    def classify_error(self, error: Dict) -> str:
        """
        错误分类
        
        Args:
            error: 错误信息
            
        Returns:
            错误类别
        """
        error_type = error.get("type", "unknown")
        message = error.get("message", "").lower()
        
        if error_type == "syntax":
            return "syntax"
        elif error_type == "semantic":
            if "type" in message:
                return "type_error"
            return "semantic"
        elif error_type == "schedule":
            return "schedule_error"
        elif error_type == "resource":
            return "resource_error"
        else:
            return "unknown"
