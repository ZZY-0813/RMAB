"""
代码生成Agent (UCR DAG版本)

基于知识库生成UCR DAG格式的协议
"""

from typing import Optional, List, Dict
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

from .base_agent import BaseAgent, AgentContext
from models.ucr_dag import UCRDAG, UCRNode, UCREdge, UCRNodeType

class CodeGenAgent(BaseAgent):
    """
    代码生成Agent - UCR DAG版本
    
    基于需求解析的DAG和知识库，生成完整的UCR DAG协议
    """
    
    def __init__(self, llm_model: str = "moonshot-v1-8k"):
        super().__init__("CodeGenAgent", llm_model)
        import os
        self.llm = ChatOpenAI(
            model=llm_model,
            temperature=0.2,
            api_key=os.getenv("KIMI_API_KEY"),
            base_url="https://api.moonshot.cn/v1"
        )
    def execute(self, context: AgentContext) -> AgentContext:
        """
        执行代码生成
        
        Args:
            context: 包含DAG和知识包的上下文
            
        Returns:
            包含生成DAG文本的更新上下文
        """
        self.log("开始生成UCR DAG...")
        
        # 如果已有DAG，直接使用
        if context.odg and isinstance(context.odg, UCRDAG):
            dag = context.odg
            # 完善DAG
            dag = self._refine_dag(dag, context)
        else:
            # 从查询生成
            dag = self._generate_dag_from_query(context.query, context.knowledge)
        
        # 转换为文本
        dag_text = dag.to_dag_text()
        context.biocode = dag_text  # 复用biocode字段存储DAG文本
        
        self.log(f"生成DAG完成，长度: {len(dag_text)} 字符")
        return context
    
    def _refine_dag(self, dag: UCRDAG, context: AgentContext) -> UCRDAG:
        """完善DAG"""
        # 添加描述
        dag.description = f"Generated from: {context.query}"
        
        # 确保有输出节点
        leaves = dag.get_leaves()
        has_output = any(dag.get_node(l).type == UCRNodeType.OUTPUT for l in leaves)
        
        if not has_output and leaves:
            # 添加输出节点
            max_id = max(n.id for n in dag.nodes)
            output_node = UCRNode(
                id=max_id + 1,
                type=UCRNodeType.OUTPUT,
                param1="output",
                param2="",
                name=f"OUT{max_id + 1}"
            )
            dag.add_node(output_node)
            
            # 连接所有叶子节点到输出
            for leaf_id in leaves:
                if dag.get_node(leaf_id).type != UCRNodeType.OUTPUT:
                    dag.add_edge(UCREdge(source=leaf_id, target=max_id + 1))
        
        return dag
    
    def _generate_dag_from_query(self, query: str, knowledge: Optional[Dict]) -> UCRDAG:
        """基于查询和知识库生成DAG"""
        
        # 构建提示
        knowledge_text = self._format_knowledge(knowledge)
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", f"""你是一个专业的DMFB生物芯片协议设计专家。

你的任务是根据用户需求，生成UCR DAG格式的协议。

## UCR DAG格式规范

```
DAGNAME (ProtocolName)
NODE (id, TYPE, param1, param2, name)
EDGE (source, target)
```

## 操作类型

1. **DISPENSE** - 分配试剂
   - `NODE (id, DISPENSE, reagent_name, volume, node_name)`

2. **MIX** - 混合两个液滴
   - `NODE (id, MIX, param1, param2, name)`

3. **DILUTE** - 稀释液滴
   - `NODE (id, DILUTE, param1, param2, name)`

4. **SPLIT** - 分裂液滴
   - `NODE (id, SPLIT, param1, param2, name)`

5. **DETECT** - 检测/分析
   - `NODE (id, DETECT, param1, param2, name)`

6. **OUTPUT** - 输出结果 (只有4个参数)
   - `NODE (id, OUTPUT, output, name)`

## 参考协议示例

{knowledge_text}

## 生成规则

1. 节点ID从1开始递增
2. 先定义所有DISPENSE节点（输入）
3. 然后按依赖顺序定义其他节点
4. 每个NODE后面跟着它的出边EDGE
5. 最后定义OUTPUT节点
6. 确保没有孤立节点
7. 确保没有环

请直接输出DAG格式的协议，不要添加任何解释。"""),
            ("human", "用户需求: {query}\n\n请生成UCR DAG协议:")
        ])
        
        chain = prompt | self.llm
        response = chain.invoke({"query": query})
        
        # 解析DAG
        dag_text = self._extract_dag_text(response.content)
        dag = UCRDAG.from_dag_text(dag_text)
        
        return dag
    
    def _format_knowledge(self, knowledge: Optional[Dict]) -> str:
        """格式化知识包"""
        if not knowledge:
            return ""
        
        text = ""
        
        # 添加UCR协议示例
        examples = knowledge.get("examples", [])
        for example in examples[:3]:
            if isinstance(example, dict) and "content" in example:
                text += f"\n### 示例: {example.get('name', 'Example')}\n"
                text += f"```\n{example['content'][:800]}\n```\n"
        
        return text
    
    def _extract_dag_text(self, content: str) -> str:
        """从LLM响应中提取DAG文本"""
        import re
        
        # 尝试提取代码块
        dag_match = re.search(r'```(?:dag|ucr)?\n(.*?)```', content, re.DOTALL)
        if dag_match:
            return dag_match.group(1).strip()
        
        # 尝试查找DAGNAME
        dagname_match = re.search(r'(DAGNAME\s*\(.*?\).*)', content, re.DOTALL)
        if dagname_match:
            return dagname_match.group(1).strip()
        
        return content.strip()
    
    def generate_with_feedback(self, context: AgentContext, 
                               previous_dag: str, 
                               errors: List[Dict]) -> str:
        """
        基于反馈生成修正的DAG
        
        Args:
            context: 当前上下文
            previous_dag: 之前的DAG文本
            errors: 错误列表
            
        Returns:
            修正后的DAG文本
        """
        error_text = "\n".join([f"- [{e.get('type')}] {e.get('message')}" for e in errors])
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", """你是一个DMFB协议修正专家。

请根据错误信息，修正以下UCR DAG协议。"""),
            ("human", f"""原始DAG:
```
{previous_dag}
```

发现的错误:
{error_text}

请输出修正后的DAG:
""")
        ])
        
        chain = prompt | self.llm
        response = chain.invoke({})
        
        return self._extract_dag_text(response.content)
