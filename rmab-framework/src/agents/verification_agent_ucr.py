"""
验证优化Agent (UCR DAG版本)

验证UCR DAG的正确性
"""

from typing import Dict, List, Tuple
from .base_agent import BaseAgent, AgentContext
from models.ucr_dag import UCRDAG, UCRNodeType

class VerificationAgent(BaseAgent):
    """
    验证优化Agent - UCR DAG版本
    
    验证UCR DAG的正确性，包括：
    1. 语法检查
    2. 结构验证
    3. 语义检查
    """
    
    def __init__(self, llm_model: str = "gpt-4"):
        super().__init__("VerificationAgent", llm_model)
        
    def execute(self, context: AgentContext) -> AgentContext:
        """
        执行验证
        
        Args:
            context: 包含DAG文本的上下文
            
        Returns:
            包含验证结果的更新上下文
        """
        self.log("开始验证UCR DAG...")
        
        dag_text = context.biocode
        if not dag_text:
            self.log("DAG文本为空，跳过验证", "warning")
            context.verification_result = {
                "passed": False,
                "errors": [{"type": "missing", "message": "No DAG to verify"}],
                "warnings": [],
                "metrics": {}
            }
            return context
        
        errors = []
        warnings = []
        metrics = {}
        
        # 1. 解析检查
        try:
            dag = UCRDAG.from_dag_text(dag_text)
            self.log(f"解析成功: {len(dag.nodes)} 节点, {len(dag.edges)} 边")
        except Exception as e:
            errors.append({"type": "parse", "message": f"Failed to parse DAG: {str(e)}"})
            context.verification_result = {
                "passed": False,
                "errors": errors,
                "warnings": warnings,
                "metrics": {}
            }
            self.log("解析失败", "error")
            return context
        
        # 2. DAG结构验证
        valid, struct_errors = dag.validate()
        if not valid:
            errors.extend([{"type": "structure", "message": e} for e in struct_errors])
        else:
            self.log("结构验证通过 ✓")
        
        # 3. 语义检查
        semantic_errors = self._check_semantic(dag)
        if semantic_errors:
            errors.extend([{"type": "semantic", "message": e} for e in semantic_errors])
        else:
            self.log("语义检查通过 ✓")
        
        # 4. 统计信息
        stats = dag.get_statistics()
        metrics = {
            "total_nodes": stats["total_nodes"],
            "total_edges": stats["total_edges"],
            "node_types": stats["node_types"],
            "roots": stats["roots"],
            "leaves": stats["leaves"]
        }
        
        # 组装验证结果
        passed = len(errors) == 0
        
        context.verification_result = {
            "passed": passed,
            "errors": errors,
            "warnings": warnings,
            "metrics": metrics,
            "suggestions": self._generate_suggestions(errors, warnings)
        }
        
        if passed:
            self.log("验证全部通过 ✓")
        else:
            self.log(f"验证失败: {len(errors)} 个错误, {len(warnings)} 个警告")
        
        return context
    
    def _check_semantic(self, dag: UCRDAG) -> List[str]:
        """
        语义检查
        
        Args:
            dag: UCR DAG
            
        Returns:
            错误列表
        """
        errors = []
        
        # 检查每个节点的语义
        for node in dag.nodes:
            # 检查DISPENSE节点应该是根节点
            if node.type == UCRNodeType.DISPENSE:
                predecessors = dag.get_predecessors(node.id)
                if predecessors:
                    errors.append(f"DISPENSE node {node.id} should not have predecessors")
            
            # 检查OUTPUT节点应该是叶子节点
            if node.type == UCRNodeType.OUTPUT:
                successors = dag.get_successors(node.id)
                if successors:
                    errors.append(f"OUTPUT node {node.id} should not have successors")
            
            # 检查MIX/DILUTE节点应该有2个输入
            if node.type in [UCRNodeType.MIX, UCRNodeType.DILUTE]:
                predecessors = dag.get_predecessors(node.id)
                if len(predecessors) < 2:
                    errors.append(f"{node.type.value} node {node.id} should have at least 2 inputs")
            
            # 检查SPLIT节点应该有1个输入和2个输出
            if node.type == UCRNodeType.SPLIT:
                predecessors = dag.get_predecessors(node.id)
                successors = dag.get_successors(node.id)
                if len(predecessors) != 1:
                    errors.append(f"SPLIT node {node.id} should have exactly 1 input")
                if len(successors) != 2:
                    errors.append(f"SPLIT node {node.id} should have exactly 2 outputs")
        
        # 检查是否有输入节点
        roots = dag.get_roots()
        if not roots:
            errors.append("DAG has no input (DISPENSE) nodes")
        
        # 检查是否有输出节点
        leaves = dag.get_leaves()
        has_output = any(dag.get_node(l).type == UCRNodeType.OUTPUT for l in leaves)
        if not has_output:
            errors.append("DAG has no OUTPUT node")
        
        return errors
    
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
            
            if error_type == "parse":
                suggestions.append("检查DAG格式是否符合规范")
                suggestions.append("确保每个NODE和EDGE格式正确")
            
            elif error_type == "structure":
                if "Cycle" in message:
                    suggestions.append("检查并移除DAG中的环")
                elif "Duplicate" in message:
                    suggestions.append("确保节点ID唯一")
            
            elif error_type == "semantic":
                if "DISPENSE" in message:
                    suggestions.append("DISPENSE节点应该是输入节点（没有入边）")
                elif "OUTPUT" in message:
                    suggestions.append("确保有OUTPUT节点作为最终输出")
                elif "MIX" in message or "DILUTE" in message:
                    suggestions.append("MIX/DILUTE节点需要至少2个输入")
                elif "SPLIT" in message:
                    suggestions.append("SPLIT节点需要1个输入和2个输出")
        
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
        
        if error_type == "parse":
            return "syntax"
        elif error_type == "structure":
            return "structure"
        elif error_type == "semantic":
            return "semantic"
        else:
            return "unknown"
