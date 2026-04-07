"""
需求解析Agent (UCR DAG版本)

将自然语言转换为UCR DAG格式
"""

import json
import re
from typing import List, Dict, Tuple, Optional
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

from .base_agent import BaseAgent, AgentContext
from models.ucr_dag import UCRDAG, UCRNode, UCREdge, UCRNodeType

class RequirementAgent(BaseAgent):
    """
    需求解析Agent - UCR DAG版本
    
    将自然语言描述转换为UCR DAG格式
    """
    
    def __init__(self, llm_model: str = "moonshot-v1-8k"):
        super().__init__("RequirementAgent", llm_model)
        import os
        self.llm = ChatOpenAI(
            model=llm_model,
            temperature=0.1,
            api_key=os.getenv("KIMI_API_KEY"),
            base_url="https://api.moonshot.cn/v1"
        )
    def execute(self, context: AgentContext) -> AgentContext:
        """
        执行需求解析
        
        Args:
            context: 包含用户查询的上下文
            
        Returns:
            包含UCR DAG的更新上下文
        """
        self.log("开始解析用户需求...")
        
        query = context.query
        
        # 1. 使用LLM直接生成UCR DAG
        try:
            dag = self._generate_dag_with_llm(query)
            context.odg = dag  # 复用odg字段存储DAG
            self.log(f"DAG生成完成: {len(dag.nodes)} 个节点, {len(dag.edges)} 条边")
        except Exception as e:
            self.log_error(e, "DAG generation")
            # 回退：使用规则生成
            dag = self._fallback_dag_generation(query)
            context.odg = dag
            self.log(f"使用回退方案生成DAG: {len(dag.nodes)} 个节点")
        
        return context
    
    def _generate_dag_with_llm(self, query: str) -> UCRDAG:
        """使用LLM生成UCR DAG"""
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", """你是一个专业的DMFB生物芯片协议设计专家。

你的任务是将自然语言描述转换为UCR DAG格式。

## UCR DAG格式规范

```
DAGNAME (ProtocolName)
NODE (id, TYPE, param1, param2, name)
EDGE (source, target)
```

## 操作类型说明

1. **DISPENSE** - 分配试剂
   - 格式: `NODE (id, DISPENSE, reagent_name, volume, node_name)`
   - 示例: `NODE (1, DISPENSE, Plasma, 10, DIS1)`

2. **MIX** - 混合两个液滴
   - 格式: `NODE (id, MIX, param1, param2, name)`
   - param1和param2通常是输入液滴的数量
   - 示例: `NODE (3, MIX, 2, 5, MIX1)`

3. **DILUTE** - 稀释液滴
   - 格式: `NODE (id, DILUTE, param1, param2, name)`

4. **SPLIT** - 分裂液滴
   - 格式: `NODE (id, SPLIT, param1, param2, name)`
   - 示例: `NODE (4, SPLIT, 2, 2, Split)`

5. **DETECT** - 检测/分析
   - 格式: `NODE (id, DETECT, param1, param2, name)`
   - 示例: `NODE (4, DETECT, 1, 5, DET1)`

6. **OUTPUT** - 输出结果 (只有4个参数)
   - 格式: `NODE (id, OUTPUT, output, name)`
   - 示例: `NODE (5, OUTPUT, output, OUT1)`

## 输出规则

1. 节点ID从1开始递增
2. DISPENSE节点是输入（没有入边）
3. OUTPUT节点是输出（没有出边）
4. EDGE定义依赖关系：source -> target
5. 每个NODE后面跟着它的出边EDGE

## 示例

输入: "混合Plasma和Glucose，然后检测"

输出:
```
DAGNAME (MixDetect)
NODE (1, DISPENSE, Plasma, 10, DIS1)
EDGE (1, 3)
NODE (2, DISPENSE, Glucose, 10, DIS2)
EDGE (2, 3)
NODE (3, MIX, 2, 5, MIX1)
EDGE (3, 4)
NODE (4, DETECT, 1, 5, DET1)
EDGE (4, 5)
NODE (5, OUTPUT, output, OUT1)
```

请直接输出DAG格式的协议，不要添加任何解释。"""),
            ("human", "{query}")
        ])
        
        chain = prompt | self.llm
        response = chain.invoke({"query": query})
        
        # 解析LLM输出
        dag_text = self._extract_dag_text(response.content)
        dag = UCRDAG.from_dag_text(dag_text)
        
        # 验证
        valid, errors = dag.validate()
        if not valid:
            self.log(f"DAG validation failed: {errors}", "warning")
        
        return dag
    
    def _extract_dag_text(self, content: str) -> str:
        """从LLM响应中提取DAG文本"""
        # 查找代码块
        import re
        
        # 尝试提取 ```dag 代码块
        dag_match = re.search(r'```(?:dag)?\n(.*?)```', content, re.DOTALL)
        if dag_match:
            return dag_match.group(1).strip()
        
        # 尝试查找DAGNAME开始的部分
        dagname_match = re.search(r'(DAGNAME\s*\(.*?\).*)', content, re.DOTALL)
        if dagname_match:
            return dagname_match.group(1).strip()
        
        # 返回整个内容
        return content.strip()
    
    def _fallback_dag_generation(self, query: str) -> UCRDAG:
        """
        基于规则的DAG生成回退方案
        
        Args:
            query: 用户查询
            
        Returns:
            UCR DAG
        """
        dag = UCRDAG(name="GeneratedProtocol")
        
        # 提取试剂
        reagents = self._extract_reagents(query)
        
        # 提取操作
        operations = self._extract_operations(query)
        
        # 构建DAG
        node_id = 1
        last_node_id = None
        
        # 创建DISPENSE节点
        dispense_nodes = []
        for reagent in reagents:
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
        
        # 根据操作创建节点
        if "混合" in query or "mix" in query.lower():
            if len(dispense_nodes) >= 2:
                # 创建MIX节点
                mix_node = UCRNode(
                    id=node_id,
                    type=UCRNodeType.MIX,
                    param1="2",
                    param2="5",
                    name=f"MIX{node_id}"
                )
                dag.add_node(mix_node)
                
                # 添加边
                for d_id in dispense_nodes:
                    dag.add_edge(UCREdge(source=d_id, target=node_id))
                
                last_node_id = node_id
                node_id += 1
        
        # 检测操作
        if "检测" in query or "detect" in query.lower() or "sense" in query.lower():
            detect_node = UCRNode(
                id=node_id,
                type=UCRNodeType.DETECT,
                param1="1",
                param2="5",
                name=f"DET{node_id}"
            )
            dag.add_node(detect_node)
            
            if last_node_id:
                dag.add_edge(UCREdge(source=last_node_id, target=node_id))
            
            last_node_id = node_id
            node_id += 1
        
        # 输出节点
        if last_node_id:
            output_node = UCRNode(
                id=node_id,
                type=UCRNodeType.OUTPUT,
                param1="output",
                param2="",
                name=f"OUT{node_id}"
            )
            dag.add_node(output_node)
            dag.add_edge(UCREdge(source=last_node_id, target=node_id))
        
        return dag
    
    def _extract_reagents(self, query: str) -> List[str]:
        """从查询中提取试剂名称"""
        # 常见试剂列表
        common_reagents = [
            "Plasma", "Glucose", "Lactate", "Serum", "Sample",
            "tris-hcl", "kcl", "bovine", "gelatin", "primer",
            "beosynucleotide", "amplitag", "lambda",
            "Reactant1", "Reactant2", "Reactant3", "Reactant4",
            "buffer", "reactant"
        ]
        
        found = []
        for reagent in common_reagents:
            if reagent.lower() in query.lower():
                found.append(reagent)
        
        # 如果没有找到，使用默认试剂
        if not found:
            found = ["Sample", "Reagent"]
        
        return found[:4]  # 最多4个试剂
    
    def _extract_operations(self, query: str) -> List[str]:
        """从查询中提取操作"""
        operations = []
        
        op_keywords = {
            "混合": "MIX",
            "mix": "MIX",
            "稀释": "DILUTE",
            "dilute": "DILUTE",
            "分裂": "SPLIT",
            "split": "SPLIT",
            "检测": "DETECT",
            "detect": "DETECT",
            "sense": "DETECT",
            "加热": "HEAT",
            "heat": "HEAT",
            "冷却": "COOL",
            "cool": "COOL"
        }
        
        for keyword, op in op_keywords.items():
            if keyword in query.lower():
                operations.append(op)
        
        return operations
