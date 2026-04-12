"""
RMAB框架主程序 (UCR DAG版本) - 阶段二完整实现

基于三层代理架构与自校正循环：
- 规划层：需求理解 + 知识检索
- 执行层：代码生成 + 语法自纠错（小循环）
- 验证层：生物逻辑验证 + 错误路由（大循环）
"""

import os
import sys
import json
from typing import Dict, Any, Optional, List
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.syntax import Syntax
from rich.table import Table

# 加载环境变量
load_dotenv()

# 添加src到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agents.requirement_agent_ucr import RequirementAgent
from agents.retrieval_agent_ucr import RetrievalAgent
from agents.codegen_agent_ucr import CodeGenAgent
from agents.verification_agent_ucr import VerificationAgent
from models.context import AgentContext, Layer, ErrorType
from models.ucr_dag import UCRDAG

console = Console()


class WorkflowOrchestrator:
    """
    工作流编排器 - 阶段二核心
    
    管理三层代理的协作与自校正循环：
    - 小循环：执行层内的语法错误自纠错（最多3次）
    - 大循环：跨层回退（理解偏差/逻辑错误时回退到规划层）
    """
    
    def __init__(self, 
                 llm_model: str = None,
                 max_iterations: int = 3):
        """
        初始化工作流编排器
        
        Args:
            llm_model: LLM模型名称
            max_iterations: 最大大循环次数（规划层重试次数）
        """
        self.llm_model = llm_model or os.getenv("MODEL_NAME", "moonshot-v1-8k")
        self.max_iterations = max_iterations
        
        # 初始化三层Agent
        console.print(f"[dim]初始化工作流编排器 (模型: {self.llm_model})[/dim]")

        # 规划层：需求理解 + 知识检索
        # 共享 RetrievalAgent 避免重复初始化
        self.retrieval_agent = RetrievalAgent(self.llm_model)
        self.planning_agent = RequirementAgent(self.llm_model, retrieval_agent=self.retrieval_agent)
        
        # 执行层：代码生成 + 自纠错
        self.execution_agent = CodeGenAgent(self.llm_model)
        
        # 验证层：逻辑验证
        self.verification_agent = VerificationAgent(self.llm_model)
    
    def execute(self, query: str, verbose: bool = True) -> Dict[str, Any]:
        """
        执行完整工作流
        
        Args:
            query: 自然语言描述
            verbose: 是否显示详细输出
            
        Returns:
            执行结果
        """
        if verbose:
            console.print(Panel.fit(
                f"[bold blue]输入: {query}[/bold blue]",
                title="用户查询"
            ))
        
        # 创建上下文
        context = AgentContext(
            query=query,
            max_iterations=self.max_iterations
        )
        
        # 大循环：最多max_iterations次
        for iteration in range(self.max_iterations):
            context.iteration = iteration
            
            if verbose:
                console.print(f"\n[bold cyan]=== 大循环 {iteration + 1}/{self.max_iterations} ===[/bold cyan]")
            
            # ============ 规划层 ============
            context = self._run_planning_layer(context, verbose)
            
            # 检查规划层是否成功
            if not context.odg:
                if verbose:
                    console.print("[red]规划层失败，无法继续[/red]")
                continue
            
            # ============ 执行层（带小循环）============
            context = self._run_execution_layer(context, verbose)
            
            # 检查执行层是否成功
            if not context.biocode:
                if verbose:
                    console.print("[red]执行层失败，无法继续[/red]")
                continue
            
            # ============ 验证层 ============
            context = self._run_verification_layer(context, verbose)
            
            # 检查验证结果
            if context.verification_result and context.verification_result.get("passed"):
                # 成功！退出大循环
                if verbose:
                    console.print("[bold green][OK] 验证通过！工作流完成[/bold green]")
                break

            # 验证失败，检查是否还能继续迭代
            if iteration >= self.max_iterations - 1:
                if verbose:
                    console.print("[red][FAIL] 达到最大迭代次数，工作流失败[/red]")
                break

            # 决定是否需要大循环
            need_big_loop = self._should_trigger_big_loop(context)

            if need_big_loop:
                if verbose:
                    console.print("[yellow][WARN] 触发大循环：回退到规划层重新理解...[/yellow]")
                # 保存错误信息，传递给规划层用于改进理解
                errors = context.verification_result.get("errors", [])
                context.metadata["previous_errors"] = errors
                context.metadata["previous_iteration"] = iteration
                if verbose and errors:
                    console.print(f"[dim]  反馈给规划层的错误: {len(errors)} 个[/dim]")
                # 清空下游缓存，准备重新规划
                self._clear_downstream_cache(context)
                continue
            else:
                # 小循环错误（语法/结构）：由执行层内部处理
                # 注意：执行层内部的 _run_execution_layer 已经包含小循环
                # 如果执行层返回后仍然失败，说明小循环已用尽
                if verbose:
                    console.print("[yellow][WARN] 执行层小循环未能修复，进入下一轮大循环...[/yellow]")
                # 保存验证错误到 metadata 供规划层参考
                verification_errors = context.verification_result.get("errors", [])
                context.metadata["previous_errors"] = verification_errors
                context.metadata["previous_iteration"] = iteration
                # 清空下游缓存
                self._clear_downstream_cache(context)
                continue
        
        # 显示执行路径
        if verbose:
            path = context.get_execution_path()
            if path:
                console.print(f"\n[dim]执行路径: {' -> '.join(path)}[/dim]")
        
        # 组装结果
        return self._assemble_result(context)
    
    def _run_planning_layer(self, context: AgentContext, verbose: bool) -> AgentContext:
        """运行规划层"""
        if verbose:
            console.print("\n[dim]--- 规划层（理解+检索）---[/dim]")

        # 进入规划层
        context.enter_layer(Layer.PLANNING)

        try:
            # 规划层内部已并行处理需求理解和知识检索
            context = self.planning_agent.execute(context)

            if verbose and context.odg:
                keywords = context.knowledge.get("keywords", [])
                protocols = context.knowledge.get("reference_protocols", [])
                console.print(f"[green][OK][/green] 意图理解: {len(keywords)} 关键词")
                console.print(f"[dim]   关键词: {', '.join(keywords[:5])}[/dim]")
                console.print(f"[green][OK][/green] 知识检索: {len(protocols)} 个相关协议")

            # 标记成功
            context.exit_layer(Layer.PLANNING, success=True)

        except Exception as e:
            if verbose:
                console.print(f"[red][FAIL] 规划层错误: {e}[/red]")
            context.handle_error(ErrorType.UNDERSTANDING_MISMATCH, str(e))
            context.exit_layer(Layer.PLANNING, success=False)

        return context
    
    def _run_execution_layer(self, context: AgentContext, verbose: bool, verification_errors: List[Dict] = None) -> AgentContext:
        """
        运行执行层（包含小循环）
        
        Args:
            context: Agent上下文
            verbose: 是否显示详细输出
            verification_errors: 验证层发现的错误（结构错误重试时传入）
        """
        if verbose:
            console.print("\n[dim]--- 执行层（生成+自纠错）---[/dim]")
        
        # 如果有验证错误，保存到context供执行层使用
        if verification_errors:
            context.metadata["verification_errors"] = verification_errors
            if verbose:
                console.print(f"[dim]  接收到验证错误反馈: {len(verification_errors)} 个[/dim]")
        
        # 执行层内部已经实现了小循环（最多3次语法纠错）
        context = self.execution_agent.execute(context)
        
        # 清除验证错误（避免影响下次）
        if "verification_errors" in context.metadata:
            del context.metadata["verification_errors"]
        
        if verbose and context.biocode:
            attempts = context.metadata.get("syntax_attempts", 1)
            fixed = context.metadata.get("syntax_fixed", False)
            
            if fixed:
                console.print(f"[green][OK][/green] 代码生成（含自纠错）: 第{attempts}次成功")
            else:
                console.print(f"[green][OK][/green] 代码生成: 一次通过")
            
            # 显示行数
            lines = len(context.biocode.strip().split('\n'))
            console.print(f"[dim]   生成 {lines} 行DAG代码[/dim]")
            
            # 显示语法错误（如果有）
            syntax_errors = context.metadata.get("syntax_errors", [])
            if syntax_errors and not context.metadata.get("syntax_valid", True):
                console.print(f"[yellow][WARN] 语法警告: {len(syntax_errors)} 个问题[/yellow]")
        
        return context
    
    def _run_verification_layer(self, context: AgentContext, verbose: bool) -> AgentContext:
        """运行验证层"""
        if verbose:
            console.print("\n[dim]--- 验证层（逻辑验证）---[/dim]")
        
        context = self.verification_agent.execute(context)
        
        if context.verification_result:
            passed = context.verification_result.get("passed", False)
            errors = context.verification_result.get("errors", [])
            error_type = context.verification_result.get("error_type")
            
            if verbose:
                if passed:
                    console.print("[bold green][OK] 验证通过！[/bold green]")
                    metrics = context.verification_result.get("metrics", {})
                    if metrics:
                        console.print(f"[dim]   节点: {metrics.get('total_nodes', 0)}, "
                                    f"边: {metrics.get('total_edges', 0)}[/dim]")
                else:
                    console.print(f"[yellow][WARN] 验证失败: {len(errors)} 个错误[/yellow]")
                    if error_type:
                        console.print(f"[dim]   错误类型: {error_type.value}[/dim]")
                    
                    # 显示前3个错误
                    for i, error in enumerate(errors[:3], 1):
                        msg = error.get("message", "")
                        console.print(f"[dim]   {i}. {msg}[/dim]")
        
        return context
    
    def _should_trigger_big_loop(self, context: AgentContext) -> bool:
        """
        判断是否需要触发大循环

        大循环触发条件（需回退到规划层重新理解）：
        - UNDERSTANDING_MISMATCH: 理解偏差
        - BIOLOGIC_INVALID: 生物逻辑错误
        - COMPLETENESS_ISSUE: 完整性问题

        小循环条件（执行层内部修复）：
        - SYNTAX_ERROR: 语法错误
        - STRUCTURE_ERROR: 结构错误

        Returns:
            bool: 是否需要触发大循环
        """
        if not context.verification_result:
            return False

        error_type = context.verification_result.get("error_type")

        # 这些错误类型需要回退到规划层重新理解
        big_loop_errors = [
            ErrorType.UNDERSTANDING_MISMATCH,
            ErrorType.BIOLOGIC_INVALID,
            ErrorType.COMPLETENESS_ISSUE,
            ErrorType.KNOWLEDGE_CONFLICT,
        ]

        # 结构错误由执行层小循环处理，不触发大循环
        small_loop_errors = [
            ErrorType.SYNTAX_ERROR,
            ErrorType.FORMAT_ERROR,
            ErrorType.STRUCTURE_ERROR,
        ]

        if error_type in big_loop_errors:
            return True
        elif error_type in small_loop_errors:
            return False
        else:
            # 未知错误类型，默认小循环处理
            return False
    
    def _clear_downstream_cache(self, context: AgentContext):
        """
        清空下游缓存（大循环时调用）
        
        清空内容：
        - 执行层缓存（biocode）
        - 验证层缓存（verification_result）
        
        保留内容：
        - 规划层结果（odg, knowledge）
        """
        # 清空执行层结果
        context.biocode = ""
        
        # 清空验证层结果
        context.verification_result = None
        
        # 重置执行层状态
        if Layer.EXECUTION in context.layer_states:
            context.layer_states[Layer.EXECUTION].attempt_count = 0
            context.layer_states[Layer.EXECUTION].status = "pending"
        
        # 重置验证层状态
        if Layer.VERIFICATION in context.layer_states:
            context.layer_states[Layer.VERIFICATION].attempt_count = 0
            context.layer_states[Layer.VERIFICATION].status = "pending"
    
    def _assemble_result(self, context: AgentContext) -> Dict[str, Any]:
        """组装最终结果"""
        success = (
            context.verification_result is not None and 
            context.verification_result.get("passed", False)
        )
        
        result = {
            "query": context.query,
            "dag": context.biocode,
            "verification": context.verification_result,
            "iterations": context.iteration + 1,
            "success": success,
            "metadata": {
                "keywords": context.knowledge.get("keywords", []),
                "reagents": context.knowledge.get("reagents", []),
                "reference_protocols": [
                    p.get("name", "") 
                    for p in context.knowledge.get("reference_protocols", [])
                ],
                "execution_path": context.get_execution_path(),
                "layer_attempts": {
                    layer.value: state.attempt_count 
                    for layer, state in context.layer_states.items()
                },
                "syntax_attempts": context.metadata.get("syntax_attempts", 0),
                "syntax_fixed": context.metadata.get("syntax_fixed", False),
                "total_errors": len(context.error_history)
            }
        }
        
        return result


# 保持向后兼容的类名
RMABFramework = WorkflowOrchestrator


def print_result(result: Dict[str, Any]):
    """打印生成结果"""
    console.print("\n" + "="*60)
    
    # DAG
    if result.get("dag"):
        console.print("\n[bold]生成的UCR DAG:[/bold]")
        syntax = Syntax(result["dag"], "text", theme="monokai", line_numbers=True)
        console.print(Panel(syntax, title="UCR DAG", border_style="green"))
    
    # 统计
    console.print("\n[bold]执行统计:[/bold]")
    
    table = Table(show_header=False, box=None)
    table.add_row("大循环次数", str(result["iterations"]))
    table.add_row("验证通过", "[OK]" if result["success"] else "[FAIL]")
    
    metadata = result.get("metadata", {})
    
    if metadata.get("syntax_attempts"):
        table.add_row("语法尝试", str(metadata["syntax_attempts"]))
    
    if metadata.get("layer_attempts"):
        attempts = metadata["layer_attempts"]
        table.add_row("层尝试次数", f"规划:{attempts.get('planning',0)} 执行:{attempts.get('execution',0)} 验证:{attempts.get('verification',0)}")
    
    if result.get("verification"):
        metrics = result["verification"].get("metrics", {})
        if metrics.get("total_nodes"):
            table.add_row("节点数", str(metrics["total_nodes"]))
        if metrics.get("total_edges"):
            table.add_row("边数", str(metrics["total_edges"]))
        if metrics.get("node_types"):
            table.add_row("操作类型", str(metrics["node_types"]))
    
    console.print(table)
    
    # 错误
    if result.get("verification"):
        errors = result["verification"].get("errors", [])
        if errors:
            console.print(f"\n[bold red]错误 ({len(errors)}):[/bold red]")
            for i, error in enumerate(errors[:5], 1):
                msg = error.get("message", "")
                err_type = error.get("type", "unknown")
                console.print(f"  {i}. [{err_type}] {msg}")
    
    # 执行路径
    if metadata.get("execution_path"):
        console.print(f"\n[dim]执行路径: {' -> '.join(metadata['execution_path'])}[/dim]")
    
    console.print("\n" + "="*60)


def main():
    """主函数"""
    console.print(Panel.fit(
        "[bold green]RMAB框架 - 阶段二完整实现[/bold green]\n"
        "基于三层代理架构与自校正循环\n"
        "输出格式: UCR DAG",
        title="欢迎使用",
        border_style="blue"
    ))
    
    # 检查API密钥
    if not os.getenv("KIMI_API_KEY") and not os.getenv("OPENAI_API_KEY"):
        console.print("[red]错误: 未设置 API Key 环境变量[/red]")
        console.print("请设置 KIMI_API_KEY 或 OPENAI_API_KEY")
        return
    
    # 创建工作流编排器
    orchestrator = WorkflowOrchestrator()
    
    # 示例查询
    examples = [
        "混合Plasma和Glucose，然后检测",
        "执行PCR扩增：混合tris-hcl、kcl、bovine和gelatin",
        "稀释样品两次，然后输出",
        "分裂液滴为两份，分别与不同试剂混合",
    ]
    
    console.print("\n[bold]示例查询:[/bold]")
    for i, example in enumerate(examples, 1):
        console.print(f"{i}. {example}")
    
    console.print("\n" + "="*60)
    
    # 交互模式
    while True:
        console.print("\n[bold]请选择:[/bold]")
        console.print("1-4: 运行示例")
        console.print("0: 自定义输入")
        console.print("q: 退出")
        
        choice = console.input("\n[bold]选择: [/bold]").strip().lower()
        
        if choice == 'q':
            console.print("[green]再见![/green]")
            break
        
        if choice == '0':
            query = console.input("[bold]请输入自然语言描述: [/bold]").strip()
            if not query:
                continue
        elif choice in ['1', '2', '3', '4']:
            query = examples[int(choice) - 1]
        else:
            console.print("[red]无效选择[/red]")
            continue
        
        # 执行工作流
        result = orchestrator.execute(query)
        
        # 打印结果
        print_result(result)


if __name__ == "__main__":
    main()
