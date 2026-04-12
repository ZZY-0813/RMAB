"""
Planning Layer - 规划层

职责：需求理解 + 知识检索
输入：自然语言查询
输出：ODG (Operation Dependency Graph) + 相关知识
"""

import os
import sys
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from langchain_openai import ChatOpenAI
from models.context import AgentContext, Layer
from models.ucr_dag import UCRDAG, UCRNode, UCREdge


@dataclass
class UnderstandingResult:
    """需求理解结果"""
    operations: List[Dict[str, Any]]  # 操作列表
    reagents: List[str]               # 试剂列表
    parameters: Dict[str, Any]        # 参数
    keywords: List[str]               # 关键词


class PlanningLayer:
    """
    规划层Agent
    
    合并原RequirementAgent + RetrievalAgent的功能
    1. 理解用户意图，生成ODG
    2. 检索相关UCR协议
    """
    
    def __init__(self, llm: ChatOpenAI = None):
        """
        初始化规划层
        
        Args:
            llm: LLM实例，如果为None则创建默认实例
        """
        self.llm = llm or self._create_default_llm()
        self.retrieval_agent = self._create_retrieval_agent()
    
    def _create_default_llm(self) -> ChatOpenAI:
        """创建默认LLM实例"""
        import os
        from dotenv import load_dotenv
        load_dotenv()
        
        api_key = os.getenv("KIMI_API_KEY") or os.getenv("OPENAI_API_KEY")
        base_url = os.getenv("OPENAI_API_BASE", "https://api.moonshot.cn/v1")
        model = os.getenv("MODEL_NAME", "moonshot-v1-8k")
        
        if not api_key:
            raise ValueError("未设置 API Key")
        
        return ChatOpenAI(
            model=model,
            api_key=api_key,
            base_url=base_url,
            temperature=0.1
        )
    
    def _create_retrieval_agent(self):
        """创建检索代理"""
        try:
            from agents.retrieval_agent_ucr import RetrievalAgent
            return RetrievalAgent(llm=self.llm)
        except Exception as e:
            print(f"[PlanningLayer] 检索Agent初始化失败: {e}")
            return None
    
    def execute(self, context: AgentContext) -> AgentContext:
        """
        执行规划层任务
        
        Args:
            context: Agent上下文
            
        Returns:
            更新后的上下文
        """
        # 进入规划层
        context.enter_layer(Layer.PLANNING)
        
        try:
            # 1. 理解需求
            understanding = self._understand_requirement(context.query)
            
            # 2. 生成ODG
            odg = self._generate_odg(understanding)
            context.odg = odg
            
            # 3. 检索相关知识
            if self.retrieval_agent:
                retrieval_result = self.retrieval_agent.retrieve(
                    query=context.query,
                    keywords=understanding.keywords
                )
                context.knowledge = {
                    "keywords": understanding.keywords,
                    "reagents": understanding.reagents,
                    "reference_protocols": retrieval_result.get("protocols", []),
                    "total_docs": retrieval_result.get("total_docs", 0)
                }
            else:
                context.knowledge = {
                    "keywords": understanding.keywords,
                    "reagents": understanding.reagents,
                    "reference_protocols": [],
                    "total_docs": 0
                }
            
            # 标记成功
            context.exit_layer(Layer.PLANNING, success=True)
            
        except Exception as e:
            # 记录错误
            context.handle_error(
                error_type="understanding_mismatch",
                detail=str(e)
            )
            context.exit_layer(Layer.PLANNING, success=False)
        
        return context
    
    def _understand_requirement(self, query: str) -> UnderstandingResult:
        """
        使用LLM理解需求
        
        Args:
            query: 用户查询
            
        Returns:
            理解结果
        """
        prompt = f"""你是一个DMFB（数字微流控芯片）协议设计专家。

请分析以下自然语言描述，提取关键信息并生成操作依赖图（ODG）：

用户描述：
{query}

请提取：
1. 操作列表（按执行顺序）
2. 使用的试剂及其体积
3. 关键参数（温度、时间等）
4. 关键词（用于检索参考协议）

输出格式（JSON）：
{{
    "operations": [
        {{"type": "DISPENSE", "reagent": "试剂名", "volume": "体积"}},
        {{"type": "MIX", "inputs": [1, 2], "params": {{}}}},
        {{"type": "OUTPUT"}}
    ],
    "reagents": ["试剂1", "试剂2"],
    "parameters": {{"temperature": "温度", "time": "时间"}},
    "keywords": ["关键词1", "关键词2"]
}}

注意：
- DISPENSE: 分配试剂（只有出边，没有入边）
- MIX: 混合两个液滴
- DILUTE: 稀释
- HEAT: 加热
- DETECT: 检测
- OUTPUT: 输出结果（只有入边，没有出边）
"""
        
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            # 解析JSON
            import json
            # 提取JSON部分
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            
            data = json.loads(content)
            
            return UnderstandingResult(
                operations=data.get("operations", []),
                reagents=data.get("reagents", []),
                parameters=data.get("parameters", {}),
                keywords=data.get("keywords", [])
            )
            
        except Exception as e:
            # 回退：使用简单规则提取
            return self._fallback_understanding(query)
    
    def _fallback_understanding(self, query: str) -> UnderstandingResult:
        """
        基于规则的需求理解（回退方案）
        
        Args:
            query: 用户查询
            
        Returns:
            理解结果
        """
        import re
        
        query_lower = query.lower()
        
        # 提取试剂（大写单词）
        reagents = re.findall(r'\b[A-Z][a-z]+(?:-[a-z]+)?\b', query)
        
        # 提取体积（数字+单位）
        volumes = re.findall(r'(\d+)\s*(ul|ml|μl|nL)', query_lower)
        
        # 关键词提取
        keywords = []
        if 'pcr' in query_lower:
            keywords.append('PCR')
        if 'mix' in query_lower or '混合' in query:
            keywords.append('MIX')
        if 'dilute' in query_lower or '稀释' in query:
            keywords.append('DILUTE')
        if 'split' in query_lower or '分裂' in query:
            keywords.append('SPLIT')
        if 'detect' in query_lower or '检测' in query:
            keywords.append('DETECT')
        
        # 构建操作序列
        operations = []
        
        # 每个试剂一个DISPENSE
        for i, reagent in enumerate(reagents):
            volume = volumes[i][0] if i < len(volumes) else "10"
            operations.append({
                "type": "DISPENSE",
                "reagent": reagent,
                "volume": volume
            })
        
        # 如果有多个试剂，添加MIX
        if len(reagents) >= 2:
            operations.append({
                "type": "MIX",
                "inputs": list(range(1, len(reagents) + 1)),
                "params": {}
            })
        
        # 默认添加OUTPUT
        operations.append({"type": "OUTPUT"})
        
        return UnderstandingResult(
            operations=operations,
            reagents=reagents,
            parameters={},
            keywords=keywords if keywords else ["MIX"]
        )
    
    def _generate_odg(self, understanding: UnderstandingResult) -> UCRDAG:
        """
        根据理解结果生成ODG
        
        Args:
            understanding: 理解结果
            
        Returns:
            UCR DAG
        """
        nodes = []
        edges = []
        node_id = 1
        
        # 跟踪最后一个操作节点（用于连接OUTPUT）
        last_op_ids = []
        dispense_ids = []
        
        for op in understanding.operations:
            op_type = op.get("type", "DISPENSE")
            
            if op_type == "DISPENSE":
                reagent = op.get("reagent", "Sample")
                volume = str(op.get("volume", "10"))
                nodes.append(UCRNode(
                    id=node_id,
                    type="DISPENSE",
                    param1=reagent,
                    param2=volume,
                    name=f"DIS{node_id}"
                ))
                dispense_ids.append(node_id)
                last_op_ids = [node_id]
                
            elif op_type in ["MIX", "DILUTE"]:
                inputs = op.get("inputs", [])
                if len(inputs) >= 2:
                    # 连接到输入节点
                    for inp in inputs[:2]:
                        edges.append((inp, node_id))
                else:
                    # 默认连接到上一个操作
                    for prev_id in last_op_ids:
                        edges.append((prev_id, node_id))
                
                nodes.append(UCRNode(
                    id=node_id,
                    type=op_type,
                    param1=str(len(inputs)) if inputs else "2",
                    param2="5",
                    name=f"{op_type[:3]}{node_id}"
                ))
                last_op_ids = [node_id]
                
            elif op_type in ["HEAT", "DETECT"]:
                # 连接到上一个操作
                for prev_id in last_op_ids:
                    edges.append((prev_id, node_id))
                
                nodes.append(UCRNode(
                    id=node_id,
                    type=op_type,
                    param1=op.get("param1", "1"),
                    param2=op.get("param2", "5"),
                    name=f"{op_type[:3]}{node_id}"
                ))
                last_op_ids = [node_id]
                
            elif op_type == "OUTPUT":
                # 连接到所有未连接的操作
                for prev_id in last_op_ids:
                    edges.append((prev_id, node_id))
                
                nodes.append(UCRNode(
                    id=node_id,
                    type="OUTPUT",
                    param1="output",
                    param2="",
                    name=f"OUT{node_id}"
                ))
            
            node_id += 1
        
        # 如果没有OUTPUT，自动添加
        if not any(n.type == "OUTPUT" for n in nodes):
            nodes.append(UCRNode(
                id=node_id,
                type="OUTPUT",
                param1="output",
                param2="",
                name=f"OUT{node_id}"
            ))
            for prev_id in last_op_ids:
                edges.append((prev_id, node_id))
        
        return UCRDAG(
            name="GeneratedProtocol",
            nodes=nodes,
            edges=[UCREdge(source=s, target=t) for s, t in edges]
        )


if __name__ == "__main__":
    # 测试
    agent = PlanningLayer()
    
    from models.context import AgentContext
    
    context = AgentContext(query="混合Plasma和Glucose，然后检测")
    result = agent.execute(context)
    
    print("ODG:")
    if result.odg:
        print(result.odg.to_dag_text())
    
    print("\nKnowledge:")
    print(result.knowledge)
