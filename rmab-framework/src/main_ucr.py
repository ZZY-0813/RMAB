"""
RMAB框架主程序 (UCR DAG版本)

基于RAG与多Agent协同的DMFB自然语言编程框架
输出UCR DAG格式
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

# 加载环境变量
load_dotenv()

# 添加src到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agents.requirement_agent_ucr import RequirementAgent
from agents.retrieval_agent_ucr import RetrievalAgent
from agents.codegen_agent_ucr import CodeGenAgent
from agents.verification_agent_ucr import VerificationAgent
from agents.base_agent import AgentContext
from models.ucr_dag import UCRDAG

console = Console()


class RMABFramework:
    """
    RMAB框架主类 - UCR DAG版本
    
    实现四Agent协同的端到端UCR DAG生成
    """
    
    def __init__(self, 
                 llm_model: str = None,
                 max_iterations: int = 3):
        """
        初始化RMAB框架
        
        Args:
            llm_model: LLM模型名称
            max_iterations: 最大迭代次数
        """
        self.llm_model = llm_model or os.getenv("MODEL_NAME", "moonshot-v1-8k")
        self.max_iterations = max_iterations
        
        # 初始化Agent
        self.requirement_agent = RequirementAgent(self.llm_model)
        self.retrieval_agent = RetrievalAgent(self.llm_model)
        self.codegen_agent = CodeGenAgent(self.llm_model)
        self.verification_agent = VerificationAgent(self.llm_model)
        
        console.print(f"[dim]初始化RMAB框架 (UCR DAG版本, 模型: {self.llm_model})[/dim]")
    
    def generate(self, query: str, verbose: bool = True) -> Dict[str, Any]:
        """
        端到端UCR DAG生成
        
        Args:
            query: 自然语言描述
            verbose: 是否显示详细输出
            
        Returns:
            生成结果
        """
        if verbose:
            console.print(Panel.fit(
                f"[bold blue]输入: {query}[/bold blue]",
                title="用户查询"
            ))
        
        context = AgentContext(
            query=query,
            max_iterations=self.max_iterations
        )
        
        # 迭代生成
        for iteration in range(self.max_iterations):
            context.iteration = iteration
            
            if verbose:
                console.print(f"\n[bold cyan]--- 迭代 {iteration + 1}/{self.max_iterations} ---[/bold cyan]")
            
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console if verbose else None,
                transient=not verbose
            ) as progress:
                
                # 1. 需求解析
                task = progress.add_task("[cyan]需求解析...", total=None)
                context = self.requirement_agent.execute(context)
                progress.remove_task(task)
                
                if verbose and context.odg:
                    dag = context.odg
                    console.print(f"[green]✓[/green] DAG: {len(dag.nodes)} 节点, {len(dag.edges)} 边")
                
                # 2. 知识检索
                task = progress.add_task("[cyan]知识检索...", total=None)
                context = self.retrieval_agent.execute(context)
                progress.remove_task(task)
                
                # 调试输出
                if context.knowledge:
                    k = context.knowledge
                    console.print(f"[dim]调试: knowledge keys = {list(k.keys())}[/dim]")
                    console.print(f"[dim]调试: total_docs = {k.get('total_docs')}, primitives = {len(k.get('primitives', []))}, examples = {len(k.get('examples', []))}[/dim]")
                
                if verbose and context.knowledge:
                    protocols = context.knowledge.get("ucr_protocols", [])
                    primitives = context.knowledge.get("primitives", [])
                    examples = context.knowledge.get("examples", [])
                    constraints = context.knowledge.get("constraints", [])
                    total = len(primitives) + len(examples) + len(constraints) + len(protocols)
                    console.print(f"[green]✓[/green] 检索到 {total} 条相关知识: "
                                  f"{len(primitives)} 原语, {len(examples)} 示例, "
                                  f"{len(constraints)} 约束, {len(protocols)} UCR协议")
                
                # 3. 代码生成
                task = progress.add_task("[cyan]代码生成...", total=None)
                context = self.codegen_agent.execute(context)
                progress.remove_task(task)
                
                if verbose and context.biocode:
                    lines = len(context.biocode.strip().split('\n'))
                    console.print(f"[green]✓[/green] 生成 {lines} 行DAG")
                
                # 4. 验证
                task = progress.add_task("[cyan]验证优化...", total=None)
                context = self.verification_agent.execute(context)
                progress.remove_task(task)
            
            # 检查结果
            if context.verification_result:
                passed = context.verification_result.get("passed", False)
                
                if verbose:
                    if passed:
                        console.print("[bold green]✓ 验证通过![/bold green]")
                    else:
                        errors = context.verification_result.get("errors", [])
                        console.print(f"[yellow]⚠ 发现 {len(errors)} 个错误，准备修正...[/yellow]")
                
                if passed:
                    break
                elif iteration == self.max_iterations - 1:
                    if verbose:
                        console.print("[red]✗ 达到最大迭代次数，生成失败[/red]")
        
        # 组装结果
        result = {
            "query": query,
            "dag": context.biocode,
            "verification": context.verification_result,
            "iterations": context.iteration + 1,
            "success": (context.verification_result.get("passed", False) 
                       if context.verification_result else False),
            "metadata": {
                "keywords": context.metadata.get("keywords", [])
            }
        }
        
        return result
    
    def batch_generate(self, queries: List[str]) -> List[Dict[str, Any]]:
        """
        批量生成
        
        Args:
            queries: 查询列表
            
        Returns:
            结果列表
        """
        results = []
        
        for i, query in enumerate(queries, 1):
            console.print(f"\n[bold]处理 {i}/{len(queries)}: {query[:50]}...[/bold]")
            result = self.generate(query, verbose=False)
            results.append(result)
            
            status = "✓" if result["success"] else "✗"
            console.print(f"  [{status}] 迭代: {result['iterations']}, 通过: {result['success']}")
        
        return results


def print_result(result: Dict[str, Any]):
    """
    打印生成结果
    
    Args:
        result: 生成结果
    """
    console.print("\n" + "="*60)
    
    # DAG
    if result.get("dag"):
        console.print("\n[bold]生成的UCR DAG:[/bold]")
        syntax = Syntax(result["dag"], "text", theme="monokai", line_numbers=True)
        console.print(Panel(syntax, title="UCR DAG", border_style="green"))
    
    # 统计
    console.print("\n[bold]统计信息:[/bold]")
    
    from rich.table import Table
    table = Table(show_header=False, box=None)
    table.add_row("迭代次数", str(result["iterations"]))
    table.add_row("验证通过", "✓" if result["success"] else "✗")
    
    if result.get("verification"):
        metrics = result["verification"].get("metrics", {})
        if metrics.get("total_nodes"):
            table.add_row("节点数", str(metrics["total_nodes"]))
        if metrics.get("total_edges"):
            table.add_row("边数", str(metrics["total_edges"]))
        if metrics.get("node_types"):
            table.add_row("操作类型", str(metrics["node_types"]))
    
    console.print(table)
    
    # 错误和警告
    if result.get("verification"):
        errors = result["verification"].get("errors", [])
        warnings = result["verification"].get("warnings", [])
        
        if errors:
            console.print(f"\n[bold red]错误 ({len(errors)}):[/bold red]")
            for i, error in enumerate(errors[:5], 1):
                console.print(f"  {i}. [{error.get('type', 'unknown')}] {error.get('message', '')}")
        
        if warnings:
            console.print(f"\n[bold yellow]警告 ({len(warnings)}):[/bold yellow]")
            for i, warning in enumerate(warnings[:3], 1):
                console.print(f"  {i}. [{warning.get('type', 'unknown')}] {warning.get('message', '')}")
    
    console.print("\n" + "="*60)


def main():
    """主函数"""
    console.print(Panel.fit(
        "[bold green]RMAB框架 - UCR DAG版本[/bold green]\n"
        "基于RAG与多Agent协同的DMFB自然语言编程\n"
        "输出格式: UCR DAG",
        title="欢迎使用",
        border_style="blue"
    ))
    
    # 检查API密钥
    if not os.getenv("KIMI_API_KEY"):
        console.print("[red]错误: 未设置 OPENAI_API_KEY 环境变量[/red]")
        console.print("请在 .env 文件中设置你的API密钥")
        return
    
    framework = RMABFramework()
    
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
        
        # 生成
        result = framework.generate(query)
        
        # 打印结果
        print_result(result)


if __name__ == "__main__":
    main()
