"""
验证层 (Verification Layer)

精简版验证Agent
只验证生物逻辑，不验证语法（执行层已保证）
"""

from typing import Dict, List
from .base_agent import BaseAgent
try:
    from ..models.context import AgentContext, Layer, ErrorType
except ImportError:
    from models.context import AgentContext, Layer, ErrorType
from models.ucr_dag import UCRDAG, UCRNodeType


class VerificationAgent(BaseAgent):
    """
    验证层 Agent - 精简版
    
    职责：
    1. 只验证生物逻辑（试剂兼容、操作顺序、协议完整性）
    2. 不验证语法（括号、ID等由执行层保证）
    3. 错误分类，决定是否需要大循环
    """
    
    def __init__(self, llm_model: str = "gpt-4"):
        super().__init__("VerificationAgent", llm_model)
    
    def execute(self, context: AgentContext) -> AgentContext:
        """
        执行验证
        
        流程：
        1. 进入验证层
        2. 解析DAG（假设语法已正确）
        3. 验证生物逻辑
        4. 错误分类，决定路由
        5. 退出验证层
        """
        self.enter_layer(context, Layer.VERIFICATION)
        self.log("开始验证...")
        
        dag_text = context.biocode
        if not dag_text:
            self.log("DAG为空，跳过验证", "warning")
            context.verification_result = {
                "passed": False,
                "errors": [{"type": "missing", "message": "No DAG to verify"}],
                "error_type": ErrorType.UNDERSTANDING_MISMATCH,
                "metrics": {}
            }
            self.exit_layer(context, Layer.VERIFICATION, success=False)
            return context
        
        # 1. 解析DAG（假设语法已正确）
        try:
            dag = UCRDAG.from_dag_text(dag_text)
            self.log(f"DAG: {len(dag.nodes)} 节点, {len(dag.edges)} 边")
        except Exception as e:
            # 解析失败说明执行层的语法校验有漏洞
            # 但这不应该发生，标记为需要大循环
            self.log(f"解析失败: {e}", "error")
            context.verification_result = {
                "passed": False,
                "errors": [{"type": "parse", "message": str(e)}],
                "error_type": ErrorType.UNDERSTANDING_MISMATCH,
                "metrics": {}
            }
            self.exit_layer(context, Layer.VERIFICATION, success=False)
            return context
        
        # 2. 验证生物逻辑
        errors = self._check_biologic_logic(dag)
        
        # 3. 错误分类
        if errors:
            error_type = self._classify_errors(errors)
            passed = False
            self.log(f"验证失败: {len(errors)} 个逻辑错误")
        else:
            error_type = None
            passed = True
            self.log("验证通过 ✓")
        
        # 4. 统计信息
        stats = dag.get_statistics()
        metrics = {
            "total_nodes": stats["total_nodes"],
            "total_edges": stats["total_edges"],
            "node_types": stats["node_types"]
        }
        
        # 组装结果
        context.verification_result = {
            "passed": passed,
            "errors": errors,
            "error_type": error_type,
            "metrics": metrics
        }
        
        self.exit_layer(context, Layer.VERIFICATION, success=passed)
        return context
    
    def _check_biologic_logic(self, dag: UCRDAG) -> List[Dict]:
        """
        验证生物逻辑
        
        检查内容：
        1. 试剂兼容性（简化版）
        2. 操作顺序合理性
        3. 协议完整性
        """
        errors = []
        
        for node in dag.nodes:
            # 检查1: DISPENSE不应有前驱（输入节点）
            if node.type == UCRNodeType.DISPENSE:
                predecessors = dag.get_predecessors(node.id)
                if predecessors:
                    errors.append({
                        "type": "biologic_invalid",
                        "message": f"DISPENSE node {node.id} should not have predecessors",
                        "severity": "error"
                    })
            
            # 检查2: OUTPUT不应有后继（输出节点）
            if node.type == UCRNodeType.OUTPUT:
                successors = dag.get_successors(node.id)
                if successors:
                    errors.append({
                        "type": "biologic_invalid",
                        "message": f"OUTPUT node {node.id} should not have successors",
                        "severity": "error"
                    })
            
            # 检查3: MIX/DILUTE需要足够输入
            if node.type in [UCRNodeType.MIX, UCRNodeType.DILUTE]:
                predecessors = dag.get_predecessors(node.id)
                if len(predecessors) < 2:
                    errors.append({
                        "type": "completeness_issue",
                        "message": f"{node.type.value} node {node.id} should have at least 2 inputs",
                        "severity": "error"
                    })
            
            # 检查4: SPLIT需要1输入2输出
            if node.type == UCRNodeType.SPLIT:
                predecessors = dag.get_predecessors(node.id)
                successors = dag.get_successors(node.id)
                if len(predecessors) != 1:
                    errors.append({
                        "type": "biologic_invalid",
                        "message": f"SPLIT node {node.id} should have exactly 1 input",
                        "severity": "error"
                    })
                if len(successors) != 2:
                    errors.append({
                        "type": "biologic_invalid",
                        "message": f"SPLIT node {node.id} should have exactly 2 outputs",
                        "severity": "error"
                    })
        
        # 检查5: 有输入节点
        roots = dag.get_roots()
        if not roots:
            errors.append({
                "type": "completeness_issue",
                "message": "DAG has no input (DISPENSE) nodes",
                "severity": "error"
            })
        
        # 检查6: 有输出节点
        leaves = dag.get_leaves()
        has_output = any(dag.get_node(l).type == UCRNodeType.OUTPUT for l in leaves)
        if not has_output:
            errors.append({
                "type": "completeness_issue",
                "message": "DAG has no OUTPUT node",
                "severity": "error"
            })
        
        return errors
    
    def _classify_errors(self, errors: List[Dict]) -> ErrorType:
        """
        错误分类，决定路由
        
        关键区分：
        - STRUCTURE_ERROR: 拓扑结构错误（LLM可自修复）→ 执行层小循环
        - UNDERSTANDING_MISMATCH: 理解偏差（需重新理解）→ 规划层大循环
        
        Returns:
            ErrorType: 错误类型，用于路由决策
        """
        for error in errors:
            msg = error.get("message", "").lower()
            err_type = error.get("type", "").lower()
            
            # ===== 结构错误：执行层小循环可修复 =====
            # 节点连接关系错误（拓扑错误）
            if "should not have" in msg and "predecessors" in msg:
                # 如 "DISPENSE node should not have predecessors"
                # 这是结构错误，告诉LLM删除入边即可
                return ErrorType.STRUCTURE_ERROR
            
            if "should not have" in msg and "successors" in msg:
                # 如 "OUTPUT node should not have successors"
                return ErrorType.STRUCTURE_ERROR
            
            if "should have" in msg and ("input" in msg or "output" in msg):
                # 如 "MIX node should have 2 inputs"
                # 关键修复：输入不足需要添加新节点，这是完整性问题，需要规划层重新理解
                return ErrorType.COMPLETENESS_ISSUE
            
            # ===== 理解错误：需要规划层重新理解 =====
            # 缺少关键实体（理解遗漏）
            if "completeness" in err_type or "no input nodes" in msg or "no output node" in msg:
                # 完全没有输入/输出节点，说明理解有问题
                return ErrorType.COMPLETENESS_ISSUE
            
            if "missing" in err_type:
                return ErrorType.UNDERSTANDING_MISMATCH
        
        # 默认：生物逻辑错误 → 大循环
        return ErrorType.BIOLOGIC_INVALID
