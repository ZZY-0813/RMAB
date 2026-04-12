"""
规划层 (Planning Layer)

合并原RequirementAgent + RetrievalAgent
并行处理：需求理解 + 知识检索
"""

import json
import re
from typing import List, Dict, Tuple, Optional, Any
from concurrent.futures import ThreadPoolExecutor
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

from .base_agent import BaseAgent
try:
    from ..models.context import AgentContext, Layer
    from ..models.error_handler import ErrorDrivenDAGFixer
    from .intent_understander import LLMIntentUnderstander, Intent
except ImportError:
    from models.context import AgentContext, Layer
    from models.error_handler import ErrorDrivenDAGFixer
    from agents.intent_understander import LLMIntentUnderstander, Intent
from models.ucr_dag import UCRDAG, UCRNode, UCREdge, UCRNodeType


class RequirementAgent(BaseAgent):
    """
    规划层 Agent - 合并需求解析与知识检索
    
    职责：
    1. 理解用户意图（提取关键词、操作、实体）
    2. 检索参考协议（复用RetrievalAgent）
    3. 组装输出供执行层使用
    """
    
    def __init__(self, llm_model: str = "moonshot-v1-8k", retrieval_agent=None):
        super().__init__("RequirementAgent", llm_model)
        import os

        # 获取API密钥（支持KIMI_API_KEY或OPENAI_API_KEY）
        api_key = os.getenv("KIMI_API_KEY") or os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("未设置API密钥。请设置 KIMI_API_KEY 或 OPENAI_API_KEY 环境变量")

        # 获取base_url
        base_url = os.getenv("OPENAI_API_BASE", "https://api.moonshot.cn/v1")

        self.llm = ChatOpenAI(
            model=llm_model,
            temperature=0.1,
            api_key=api_key,
            base_url=base_url
        )
        # 检索Agent可以外部传入，避免重复初始化
        if retrieval_agent:
            self.retrieval_agent = retrieval_agent
        else:
            from .retrieval_agent_ucr import RetrievalAgent
            self.retrieval_agent = RetrievalAgent(llm_model)

        # 初始化基于LLM的意图理解器
        self.intent_understander = LLMIntentUnderstander(llm_model)

        # 初始化错误驱动的DAG修正器
        self.error_fixer = ErrorDrivenDAGFixer()
    
    def execute(self, context: AgentContext) -> AgentContext:
        """
        执行规划层任务
        
        流程：
        1. 进入规划层状态
        2. 检查上一轮错误反馈（大循环时）
        3. 并行执行：理解意图 + 检索知识
        4. 组装输出
        5. 退出规划层
        """
        # 进入规划层
        self.enter_layer(context, Layer.PLANNING)
        self.log(f"开始处理: {context.query}")
        
        # 检查是否有上一轮的错误反馈（大循环时）
        previous_errors = context.metadata.get("previous_errors", [])
        previous_iteration = context.metadata.get("previous_iteration", -1)
        
        if previous_errors:
            self.log(f"接收到上一轮错误反馈: {len(previous_errors)} 个错误")
            for error in previous_errors:
                self.log(f"  - {error.get('message', '')}")
        
        try:
            # ===== 并行处理 =====
            self.log("启动并行处理: 意图理解 + 知识检索")
            
            with ThreadPoolExecutor(max_workers=2) as executor:
                # 提交两个任务（传入错误反馈用于改进理解）
                future_intent = executor.submit(
                    self._extract_intent, 
                    context.query, 
                    previous_errors
                )
                future_protocols = executor.submit(
                    self.retrieval_agent.retrieve, 
                    context.query, 
                    top_k=5
                )
                
                # 等待结果
                intent = future_intent.result()
                protocols = future_protocols.result()
            
            self.log(f"意图: {len(intent.get('keywords', []))} 关键词")
            self.log(f"检索: {len(protocols)} 个参考协议")
            
            # ===== 组装知识包 =====
            context.knowledge = {
                "user_intent": intent,
                "reference_protocols": protocols,
                "keywords": intent.get("keywords", []),
                "operations": intent.get("operations", []),
                "reagents": intent.get("reagents", []),
                "previous_errors": previous_errors  # 保存错误信息供后续使用
            }
            
            # ===== 生成DAG（传入错误反馈）=====
            try:
                dag = self._generate_dag_with_llm(context.query, protocols, previous_errors)
                context.odg = dag
                self.log(f"DAG生成: {len(dag.nodes)} 节点")
            except Exception as e:
                self.log(f"LLM生成失败，使用回退: {e}")
                dag = self._fallback_dag_generation(context.query, intent, previous_errors)
                context.odg = dag
            
            # 成功退出
            self.exit_layer(context, Layer.PLANNING, success=True)
            
        except Exception as e:
            self.log_error(e, "planning")
            self.exit_layer(context, Layer.PLANNING, success=False)
            raise
        
        return context
    
    def _extract_intent(self, query: str, previous_errors: List[Dict] = None) -> Dict[str, Any]:
        """
        提取用户意图（使用基于LLM的理解）

        Args:
            query: 用户查询
            previous_errors: 上一轮的错误反馈（大循环时传入）

        Returns:
            意图理解结果
        """
        self.log(f"使用LLM进行意图理解: {query}")

        # 使用新的LLM意图理解器
        intent = self.intent_understander.understand(query, previous_errors)

        # 记录详细理解结果
        self.log(f"意图摘要: {intent.summary}")
        self.log(f"操作序列:")
        for op in intent.operations:
            self.log(f"  {op.order}. [{op.type}] {op.description}")
            if op.inputs:
                self.log(f"     输入: {', '.join(op.inputs)}")

        # 转换为旧格式以保持兼容性
        keywords = [op.type for op in intent.operations] + intent.reagents + intent.samples
        operations = [op.type for op in intent.operations]

        # 根据上一轮错误反馈改进理解
        if previous_errors:
            for error in previous_errors:
                msg = error.get("message", "").lower()
                # 如果上一轮DILUTE输入不足，确保理解到需要多个输入
                if "dilute" in msg and "input" in msg:
                    if "DILUTE" not in operations:
                        operations.append("DILUTE")
                        intent.operations.append(Operation(type="DILUTE", order=len(intent.operations)+1))
                    self.log("根据错误反馈：DILUTE需要至少2个输入源（样品+稀释液）")

        return {
            "keywords": list(set(keywords)),
            "operations": list(set(operations)),
            "reagents": intent.reagents,
            "samples": intent.samples,
            "original_query": query,
            "intent_obj": intent,  # 完整的意图对象，供后续使用
            "summary": intent.summary
        }
    
    def _generate_dag_with_llm(self, query: str, protocols: List[Dict], previous_errors: List[Dict] = None) -> UCRDAG:
        """
        使用LLM生成DAG，带参考协议和错误反馈
        
        Args:
            query: 用户查询
            protocols: 参考协议列表
            previous_errors: 上一轮的错误反馈（大循环时传入）
        """
        # 组装参考协议文本
        refs_text = ""
        for i, p in enumerate(protocols[:3], 1):
            refs_text += f"\n## 参考协议{i}: {p.get('name', 'Unknown')}\n"
            refs_text += p.get('content', '')[:500] + "\n"
        
        # 组装错误反馈文本
        error_feedback_text = ""
        if previous_errors:
            error_feedback_text = "\n\n## 上一轮错误反馈（请特别注意修正）：\n"
            for i, error in enumerate(previous_errors, 1):
                msg = error.get("message", "")
                error_feedback_text += f"{i}. {msg}\n"
            error_feedback_text += "\n请确保本轮生成的DAG修正以上错误。"
        
        # 使用通用错误处理框架生成修正建议
        fix_instructions = ""
        if previous_errors:
            fix_instructions = self.error_fixer.generate_prompt_instructions(previous_errors)

        prompt = ChatPromptTemplate.from_messages([
            ("system", f"""你是DMFB协议设计专家。

参考以下UCR协议示例：
{refs_text}
{error_feedback_text}{fix_instructions}

【参数格式规范】（严格按照示例）：
1. DISPENSE: (id, DISPENSE, reagent_name, volume, name) - param1是试剂名，param2是体积(10,20)
2. MIX: (id, MIX, input_count, output_count, name) - param1是输入数(>=2)，param2是输出数
3. DILUTE: (id, DILUTE, input_count, output_count, name) - 同MIX
4. DETECT: (id, DETECT, source, time_param, name) - param1是来源，param2是时间
5. OUTPUT: (id, OUTPUT, output, name) - 只有4个参数!

【拓扑规则】：
1. DISPENSE节点不能有入边（必须是入口）
2. MIX/DILUTE节点必须有至少2个入边
3. OUTPUT节点不能有出边（必须是出口）
4. 禁止DISPENSE→DISPENSE直连

【强制要求】：
- 每个DAG必须有至少一个DISPENSE节点作为输入
- 每个DAG必须有且仅有一个OUTPUT节点作为最终输出
- 节点之间必须通过EDGE正确连接

输出格式：
```
DAGNAME (ProtocolName)
NODE (id, TYPE, param1, param2, name)
EDGE (source, target)
```"""),
            ("human", "{query}")
        ])
        
        chain = prompt | self.llm
        response = chain.invoke({"query": query})
        
        # 解析响应
        dag_text = self._extract_dag_text(response.content)
        dag = UCRDAG.from_dag_text(dag_text)
        
        return dag
    
    def _extract_dag_text(self, content: str) -> str:
        """从LLM响应中提取DAG文本"""
        import re
        
        # 尝试提取代码块
        match = re.search(r'```(?:dag)?\n(.*?)```', content, re.DOTALL)
        if match:
            return match.group(1).strip()
        
        # 尝试查找DAGNAME开始的部分
        match = re.search(r'(DAGNAME\s*\(.*?\).*)', content, re.DOTALL)
        if match:
            return match.group(1).strip()
        
        return content.strip()
    
    def _fallback_dag_generation(self, query: str, intent: Dict, previous_errors: List[Dict] = None) -> UCRDAG:
        """
        回退：基于规则生成简单DAG

        Args:
            query: 用户查询
            intent: 意图理解结果（可能包含intent_obj）
            previous_errors: 上一轮的错误反馈（大循环时传入）
        """
        dag = UCRDAG(name="GeneratedProtocol")

        # 获取新的意图对象（如果有）
        intent_obj = intent.get("intent_obj")
        if intent_obj:
            self.log(f"使用LLM意图对象: {intent_obj.summary}")
            reagents = intent_obj.reagents
            operations = [(op.type, op.inputs) for op in intent_obj.operations]
        else:
            reagents = intent.get("reagents", [])
            operations = [(op, []) for op in intent.get("operations", [])]

        # 使用通用错误处理框架分析错误
        fix_actions = []
        if previous_errors:
            self.log(f"回退生成：使用ErrorDrivenDAGFixer分析 {len(previous_errors)} 个错误")
            fix_actions = self.error_fixer.analyze_errors(previous_errors)
            self.log(f"  生成 {len(fix_actions)} 个修正操作")
            for action in fix_actions:
                self.log(f"  - {action.action_type.name}: {action.description}")

        # 从fix_actions中提取需求
        need_input = any(a.action_type.name == "ADD_NODE" and a.node_type == "DISPENSE"
                        for a in fix_actions)
        need_output = any(a.action_type.name == "ADD_NODE" and a.node_type == "OUTPUT"
                         for a in fix_actions)
        # 保留原有的稀释液检测逻辑（在ErrorDrivenDAGFixer中未完全覆盖）
        need_diluent = False
        if previous_errors:
            for error in previous_errors:
                msg = error.get("message", "").lower()
                if "dilute" in msg and "input" in msg:
                    need_diluent = True
                    break

        # 计算需要的最小输入数量
        min_inputs_needed = 0
        for action in fix_actions:
            if hasattr(action, 'params') and action.params:
                # 从ADD_NODE操作中获取connect_to信息
                if action.params.get('connect_to'):
                    min_inputs_needed += 1

        node_id = 1
        dispense_nodes = []  # 记录所有DISPENSE节点ID

        # 根据fix_actions自动调整reagents
        if (need_input or min_inputs_needed > 0) and len(reagents) < max(2, min_inputs_needed):
            self.log(f"错误反馈要求至少{max(2, min_inputs_needed)}个输入节点，当前只有{len(reagents)}个试剂，补充默认试剂")
            while len(reagents) < max(2, min_inputs_needed):
                reagents.append(f"reagent{len(reagents)+1}")

        # 添加样品试剂节点
        for reagent in reagents[:4]:
            node = UCRNode(
                id=node_id,
                type=UCRNodeType.DISPENSE,
                param1=reagent,
                param2="10",
                name=f"DIS{node_id}"
            )
            dag.add_node(node)
            dispense_nodes.append(node_id)
            node_id += 1

        # 如果需要稀释液，添加稀释液节点
        if need_diluent and "DILUTE" in operations:
            diluent_node = UCRNode(
                id=node_id,
                type=UCRNodeType.DISPENSE,
                param1="diluent",
                param2="10",
                name=f"DIS{node_id}"
            )
            dag.add_node(diluent_node)
            dispense_nodes.append(node_id)
            node_id += 1
        
        # 添加操作节点（确保有正确的连接）
        last_op_id = None
        for op_info in operations[:3]:
            # op_info 是 (type, inputs) 元组
            op_type = op_info[0] if isinstance(op_info, tuple) else op_info
            op_inputs = op_info[1] if isinstance(op_info, tuple) and len(op_info) > 1 else []

            if op_type == "MIX":
                node = UCRNode(
                    id=node_id,
                    type=UCRNodeType.MIX,
                    param1="2",
                    param2="3",
                    name=f"MIX{node_id}"
                )
                dag.add_node(node)
                # MIX需要至少2个输入
                # 优先使用意图中识别的输入
                if op_inputs and len(op_inputs) >= 2:
                    # 如果意图识别了明确的输入，确保有足够的DISPENSE节点
                    self.log(f"MIX操作识别到输入: {op_inputs}")

                if len(dispense_nodes) >= 2:
                    dag.add_edge(UCREdge(source=dispense_nodes[0], target=node_id))
                    dag.add_edge(UCREdge(source=dispense_nodes[1], target=node_id))
                elif len(dispense_nodes) == 1:
                    dag.add_edge(UCREdge(source=dispense_nodes[0], target=node_id))
                last_op_id = node_id
                node_id += 1

            elif op_type == "DILUTE":
                node = UCRNode(
                    id=node_id,
                    type=UCRNodeType.DILUTE,
                    param1="2",
                    param2="1",
                    name=f"DIL{node_id}"
                )
                dag.add_node(node)
                # DILUTE需要至少2个输入（样品+稀释液）
                if len(dispense_nodes) >= 2:
                    dag.add_edge(UCREdge(source=dispense_nodes[0], target=node_id))
                    dag.add_edge(UCREdge(source=dispense_nodes[1], target=node_id))
                elif len(dispense_nodes) == 1:
                    dag.add_edge(UCREdge(source=dispense_nodes[0], target=node_id))
                last_op_id = node_id
                node_id += 1
        
        # 关键修复：添加输出节点（确保有输出）
        # 如果 need_output 为 True 或已经有其他节点，添加 OUTPUT 节点
        if need_output or node_id > 1:
            output_node = UCRNode(
                id=node_id,
                type=UCRNodeType.OUTPUT,
                param1="output",
                param2="",
                name=f"OUT{node_id}"
            )
            dag.add_node(output_node)
            # 连接到最后的操作节点或最后一个 DISPENSE 节点
            if last_op_id:
                dag.add_edge(UCREdge(source=last_op_id, target=node_id))
            elif dispense_nodes:
                dag.add_edge(UCREdge(source=dispense_nodes[-1], target=node_id))

        # 最终检查：如果 DAG 为空但有输入需求，创建一个最小有效 DAG
        if not dag.nodes and (need_input or need_output):
            self.log("创建最小有效DAG作为回退")
            # 添加一个默认输入节点
            input_node = UCRNode(
                id=1,
                type=UCRNodeType.DISPENSE,
                param1="sample",
                param2="10",
                name="DIS1"
            )
            dag.add_node(input_node)
            # 添加输出节点
            output_node = UCRNode(
                id=2,
                type=UCRNodeType.OUTPUT,
                param1="output",
                param2="",
                name="OUT2"
            )
            dag.add_node(output_node)
            dag.add_edge(UCREdge(source=1, target=2))

        self.log(f"回退生成完成: {len(dag.nodes)} 节点, {len(dag.edges)} 边")
        return dag
