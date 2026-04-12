"""
代码生成Agent (UCR DAG版本)

基于知识库生成UCR DAG格式的协议
"""

from typing import Optional, List, Dict
from copy import deepcopy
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
        
        # 获取API密钥（支持KIMI_API_KEY或OPENAI_API_KEY）
        api_key = os.getenv("KIMI_API_KEY") or os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("未设置API密钥。请设置 KIMI_API_KEY 或 OPENAI_API_KEY 环境变量")
        
        # 获取base_url
        base_url = os.getenv("OPENAI_API_BASE", "https://api.moonshot.cn/v1")
        
        self.llm = ChatOpenAI(
            model=llm_model,
            temperature=0.2,
            api_key=api_key,
            base_url=base_url
        )
    def execute(self, context: AgentContext) -> AgentContext:
        """
        执行代码生成（带自纠错循环）
        
        流程：
        1. 进入执行层
        2. 生成代码 → 语法校验
        3. 失败则自纠错（最多3次）
        4. 退出执行层
        
        Args:
            context: 包含DAG和知识包的上下文
            
        Returns:
            包含生成DAG文本的更新上下文
        """
        try:
            from ..models.context import Layer, ErrorType
        except ImportError:
            from models.context import Layer, ErrorType
        
        # 进入执行层
        self.enter_layer(context, Layer.EXECUTION)
        self.log("开始生成UCR DAG...")
        
        # 自纠错循环（最多3次）
        max_attempts = 3
        last_dag_text = None
        syntax_errors = []
        
        # 检查是否有验证层传来的结构错误（大循环后的重新生成）
        verification_errors = context.metadata.get("verification_errors", [])
        if verification_errors:
            self.log(f"接收到验证层错误反馈: {len(verification_errors)} 个")
        
        for attempt in range(1, max_attempts + 1):
            self.log(f"第 {attempt} 次生成尝试...")
            
            try:
                # 生成DAG
                if attempt == 1:
                    # 第一次：正常生成
                    # 如果有验证错误，使用带反馈的生成
                    if verification_errors:
                        dag_text = self.generate_with_feedback_for_verification(
                            context, verification_errors
                        )
                    else:
                        dag = self._generate_dag(context)
                        dag_text = dag.to_dag_text()
                else:
                    # 第2、3次：基于错误反馈修正
                    # 优先使用验证错误，其次是语法错误
                    errors_to_fix = verification_errors if verification_errors else syntax_errors
                    dag_text = self.generate_with_feedback(
                        context, last_dag_text, errors_to_fix
                    )
                
                last_dag_text = dag_text
                
                # 语法校验
                is_valid, errors = self._syntax_check(dag_text)
                
                if is_valid:
                    # 成功，保存结果
                    context.biocode = dag_text
                    context.metadata["syntax_attempts"] = attempt
                    context.metadata["syntax_fixed"] = attempt > 1
                    
                    self.log(f"生成成功（第{attempt}次）")
                    self.exit_layer(context, Layer.EXECUTION, success=True)
                    return context
                else:
                    # 失败，记录错误继续循环
                    syntax_errors = errors
                    self.log(f"语法错误（第{attempt}次）: {errors}")
                    
                    if attempt < max_attempts:
                        self.log("尝试自动修正...")
                    
            except Exception as e:
                self.log_error(e, f"generation attempt {attempt}")
                # API调用失败时，尝试使用基于ODG的规则修正（不依赖LLM）
                if attempt == max_attempts:
                    if context.odg and isinstance(context.odg, UCRDAG):
                        self.log("API调用失败，使用基于ODG的规则修正...")
                        try:
                            # 使用规则修正ODG
                            errors_to_fix = verification_errors if verification_errors else []
                            fixed_dag = self._fix_dag_based_on_errors(context.odg, errors_to_fix)
                            context.biocode = fixed_dag.to_dag_text()
                            context.metadata["syntax_attempts"] = attempt
                            context.metadata["syntax_fixed"] = True
                            context.metadata["rule_based_fix"] = True
                            self.log(f"规则修正完成：{len(fixed_dag.nodes)}节点")
                            self.exit_layer(context, Layer.EXECUTION, success=True)
                            return context
                        except Exception as fix_error:
                            self.log_error(fix_error, "rule-based fix failed")
                    break
        
        # 3次都失败
        self.log(f"{max_attempts}次尝试均失败", "error")
        context.biocode = last_dag_text or ""
        context.metadata["syntax_attempts"] = max_attempts
        context.metadata["syntax_valid"] = False
        context.metadata["syntax_errors"] = syntax_errors
        
        # 标记为失败，但不抛出异常（让验证层处理或触发大循环）
        self.exit_layer(context, Layer.EXECUTION, success=False)
        return context
    
    def _generate_dag(self, context: AgentContext) -> UCRDAG:
        """
        生成/完善DAG

        策略优先级：
        1. 如果有规划层生成的ODG，优先基于ODG进行完善
        2. 否则基于查询重新生成
        """
        if context.odg and isinstance(context.odg, UCRDAG):
            self.log(f"基于规划层ODG进行完善（{len(context.odg.nodes)}节点）...")
            dag = context.odg
            # 基于ODG进行完善（自动修复结构问题、添加输出节点等）
            dag = self._refine_dag(dag, context)
        else:
            self.log("无有效ODG，基于查询重新生成...")
            dag = self._generate_dag_from_query(context.query, context.knowledge)
        return dag
    
    def _syntax_check(self, dag_text: str) -> tuple:
        """
        基础语法校验（规则引擎）
        
        Returns:
            (is_valid, errors)
        """
        errors = []
        
        # 检查1: 括号匹配
        if dag_text.count('(') != dag_text.count(')'):
            errors.append({
                "type": "bracket_mismatch",
                "message": f"括号不匹配：左{dag_text.count('(')} 右{dag_text.count(')')}"
            })
        
        # 检查2: DAGNAME存在
        if 'DAGNAME' not in dag_text:
            errors.append({
                "type": "missing_dagname",
                "message": "缺少DAGNAME定义"
            })
        
        # 检查3: NODE定义
        if 'NODE' not in dag_text:
            errors.append({
                "type": "missing_node",
                "message": "缺少NODE定义"
            })
        
        # 检查4: 节点ID连续性（简单检查）
        import re
        node_ids = re.findall(r'NODE\s*\((\d+)', dag_text)
        if node_ids:
            ids = sorted([int(x) for x in node_ids])
            expected = list(range(1, max(ids) + 1))
            if ids != expected:
                missing = set(expected) - set(ids)
                if missing:
                    errors.append({
                        "type": "node_id_gap",
                        "message": f"节点ID不连续，缺少: {sorted(missing)}"
                    })
        
        # 检查5: 基本结构
        lines = dag_text.strip().split('\n')
        has_edge = any('EDGE' in line for line in lines)
        node_count = len([l for l in lines if 'NODE' in l])
        
        if node_count > 1 and not has_edge:
            errors.append({
                "type": "missing_edge",
                "message": "多个节点但未定义EDGE连接"
            })
        
        return len(errors) == 0, errors
    
    def _refine_dag(self, dag: UCRDAG, context: AgentContext) -> UCRDAG:
        """完善DAG并自动修复结构错误"""
        # 添加描述
        dag.description = f"Generated from: {context.query}"
        
        # ===== 自动修复结构错误 =====
        self.log("自动修复结构错误...")
        
        # 1. 删除指向DISPENSE节点的边（DISPENSE必须是入口节点）
        edges_to_remove = []
        for edge in dag.edges:
            target_node = dag.get_node(edge.target)
            if target_node and target_node.type == UCRNodeType.DISPENSE:
                edges_to_remove.append(edge)
                self.log(f"修复：删除指向DISPENSE节点{edge.target}的边")
        
        for edge in edges_to_remove:
            dag.edges.remove(edge)
        
        # 2. 删除从OUTPUT节点出发的边（OUTPUT必须是出口节点）
        edges_to_remove = []
        for edge in dag.edges:
            source_node = dag.get_node(edge.source)
            if source_node and source_node.type == UCRNodeType.OUTPUT:
                edges_to_remove.append(edge)
                self.log(f"修复：删除从OUTPUT节点{edge.source}出发的边")
        
        for edge in edges_to_remove:
            dag.edges.remove(edge)
        
        # 3. 重新构建索引
        dag._rebuild_indices()
        
        # 4. 确保有输出节点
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
        
        self.log(f"修复完成：{len(dag.nodes)}节点, {len(dag.edges)}边")
        return dag
    
    def _fix_dag_based_on_errors(self, dag: UCRDAG, errors: List[Dict]) -> UCRDAG:
        """
        基于错误列表修正DAG（用于执行层重新生成时）

        Args:
            dag: 原始DAG（来自规划层的ODG）
            errors: 验证发现的错误

        Returns:
            修正后的DAG
        """
        # 边界检查：如果错误列表为空，直接返回原DAG
        if not errors:
            self.log("无错误需要修正，返回原DAG")
            return dag

        self.log(f"基于{len(errors)}个错误修正DAG...")
        
        # 创建DAG的副本进行修改
        from copy import deepcopy
        fixed_dag = deepcopy(dag)
        
        # 如果没有节点，先添加至少一个DISPENSE作为入口
        if len(fixed_dag.nodes) == 0:
            self.log("DAG为空，添加基础节点...")
            dispense_node = UCRNode(
                id=1,
                type=UCRNodeType.DISPENSE,
                param1="sample",
                param2="10",
                name="DIS1"
            )
            fixed_dag.add_node(dispense_node)
        
        for error in errors:
            msg = error.get("message", "")
            
            # 处理输入不足的错误（DILUTE/MIX需要至少2个输入）
            if "should have at least 2 inputs" in msg:
                # 提取节点ID
                import re
                match = re.search(r'(\w+)\s+node\s+(\d+)', msg, re.IGNORECASE)
                if match:
                    node_type_str = match.group(1).upper()
                    node_id = int(match.group(2))
                    
                    # 检查该节点当前的输入数量
                    predecessors = fixed_dag.get_predecessors(node_id)
                    current_inputs = len(predecessors)
                    needed_inputs = 2 - current_inputs
                    
                    if needed_inputs > 0:
                        self.log(f"节点{node_id}({node_type_str})需要{needed_inputs}个额外输入")
                        
                        # 添加新的DISPENSE节点作为输入
                        max_id = max(n.id for n in fixed_dag.nodes) if fixed_dag.nodes else 0
                        for i in range(needed_inputs):
                            new_id = max_id + i + 1
                            dispense_node = UCRNode(
                                id=new_id,
                                type=UCRNodeType.DISPENSE,
                                param1=f"reagent{i+1}",
                                param2="10",
                                name=f"DIS{new_id}"
                            )
                            fixed_dag.add_node(dispense_node)
                            fixed_dag.add_edge(UCREdge(source=new_id, target=node_id))
                            self.log(f"  添加DISPENSE节点{new_id}连接到{node_id}")
            
            # 处理缺少输入节点(DISPENSE)的错误
            elif "no input" in msg.lower() and "dispense" in msg.lower():
                self.log("添加DISPENSE输入节点...")
                # 找到没有输入的节点（非DISPENSE）
                for node in list(fixed_dag.nodes):
                    if node.type != UCRNodeType.DISPENSE and node.type != UCRNodeType.OUTPUT:
                        predecessors = fixed_dag.get_predecessors(node.id)
                        if not predecessors:
                            # 为这个节点添加一个DISPENSE输入
                            max_id = max(n.id for n in fixed_dag.nodes) if fixed_dag.nodes else 0
                            new_id = max_id + 1
                            dispense_node = UCRNode(
                                id=new_id,
                                type=UCRNodeType.DISPENSE,
                                param1="sample",
                                param2="10",
                                name=f"DIS{new_id}"
                            )
                            fixed_dag.add_node(dispense_node)
                            fixed_dag.add_edge(UCREdge(source=new_id, target=node.id))
                            self.log(f"  添加DISPENSE节点{new_id}连接到{node.id}")
            
            # 处理缺少OUTPUT节点的错误
            elif "no output" in msg.lower() or "has no output" in msg.lower() or "no output node" in msg.lower():
                self.log("添加OUTPUT节点...")
                max_id = max(n.id for n in fixed_dag.nodes) if fixed_dag.nodes else 0
                
                # 找到最后的非OUTPUT节点
                last_op_id = None
                for node in fixed_dag.nodes:
                    if node.type != UCRNodeType.OUTPUT:
                        last_op_id = node.id
                
                if last_op_id:
                    output_id = max_id + 1
                    output_node = UCRNode(
                        id=output_id,
                        type=UCRNodeType.OUTPUT,
                        param1="output",
                        param2="",
                        name=f"OUT{output_id}"
                    )
                    fixed_dag.add_node(output_node)
                    fixed_dag.add_edge(UCREdge(source=last_op_id, target=output_id))
                    self.log(f"  添加OUTPUT节点{output_id}连接到{last_op_id}")
        
        # 重新构建索引
        if fixed_dag.nodes:
            fixed_dag._rebuild_indices()
            self.log(f"修正完成：{len(fixed_dag.nodes)}节点, {len(fixed_dag.edges)}边")
        else:
            self.log("警告：修正后DAG仍为空", "warning")

        return fixed_dag
    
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

## 操作类型（参数格式必须严格按照示例）

参考上面的示例协议，各操作类型的参数格式如下：

1. **DISPENSE** - 分配试剂
   - 格式: `NODE (id, DISPENSE, reagent_name, volume, node_name)`
   - 示例: `NODE (1, DISPENSE, tris-hcl, 10, DIS1)`
   - param1: 试剂名称, param2: 体积(如10, 20)

2. **MIX** - 混合液滴
   - 格式: `NODE (id, MIX, input_count, output_count, name)`
   - 示例: `NODE (3, MIX, 2, 3, MIX1)`
   - param1: 输入数量(必须>=2), param2: 输出数量(通常为2-5)

3. **DILUTE** - 稀释液滴
   - 格式: `NODE (id, DILUTE, input_count, output_count, name)`
   - 示例: `NODE (3, DILUTE, 2, 2, DIL1)`
   - param1: 输入数量(必须>=2), param2: 输出数量

4. **SPLIT** - 分裂液滴
   - 格式: `NODE (id, SPLIT, input_count, output_count, name)`
   - param1: 输入数量(通常为1), param2: 输出数量(通常为2)

5. **DETECT** - 检测/分析
   - 格式: `NODE (id, DETECT, input_source, time/param, name)`
   - param1: 输入来源标识, param2: 检测时间或参数

6. **OUTPUT** - 输出结果
   - 格式: `NODE (id, OUTPUT, output, name)` (只有4个参数!)
   - 示例: `NODE (16, OUTPUT, output, OUT1)`

## 参考协议示例

{knowledge_text}

## 【UCR拓扑强制规则】（必须严格遵守，违反会导致验证失败）

### 物理约束规则：

1. **DISPENSE节点（分配试剂）** 
   - 必须是独立入口，**绝对不能有入边**（前驱节点）
   - 只能有出边，指向MIX/DILUTE等操作节点
   - **禁止DISPENSE→DISPENSE直连**（两个加液操作不能串联）

2. **MIX/DILUTE节点（混合/稀释）**
   - 必须有**至少2个入边**（合并至少两个来源）
   - 典型结构：`DISPENSE→MIX←DISPENSE`

3. **OUTPUT节点（输出）**
   - **绝对不能有出边**（后继节点）
   - 必须是DAG的终点（叶子节点）
   - 只能有入边，来自MIX/DILUTE/DETECT等操作

### 结构生成规则：

4. **节点ID**从1开始连续递增，不要跳过
5. **先定义所有DISPENSE节点**（输入层）
6. **每个NODE后面跟着它的出边EDGE**
7. **最后定义OUTPUT节点**（输出层）
8. **确保没有孤立节点**、**确保没有环**

## 常见错误避免（重要！）

### ❌ 错误示例1：DISPENSE有入边（致命错误）
```
NODE (1, DISPENSE, Reagent1, 10, DIS1)
EDGE (1, 2)
NODE (2, DISPENSE, Reagent2, 10, DIS2)  # 错误！节点2有来自1的入边
EDGE (2, 3)
```
**问题**：DISPENSE是入口节点，不能有前驱！

### ❌ 错误示例2：DISPENSE→DISPENSE直连（致命错误）
```
NODE (1, DISPENSE, Reagent1, 10, DIS1)
EDGE (1, 2)                             # 错误！不能连到另一个DISPENSE
NODE (2, DISPENSE, Reagent2, 10, DIS2)
```
**问题**：两个加液操作不能串联，必须都连到MIX！

### ❌ 错误示例3：MIX只有1个输入（逻辑错误）
```
NODE (1, DISPENSE, Reagent1, 10, DIS1)
EDGE (1, 2)
NODE (2, MIX, 2, 5, MIX1)               # 错误！MIX只有一个输入
EDGE (2, 3)
NODE (3, OUTPUT, output, OUT1)
```
**问题**：混合必须至少有两个来源！

### ❌ 错误示例4：OUTPUT有出边（致命错误）
```
NODE (3, MIX, 2, 5, MIX1)
EDGE (3, 4)
NODE (4, OUTPUT, output, OUT1)
EDGE (4, 5)                             # 错误！OUTPUT不能有后继
NODE (5, DETECT, 1, 5, DET1)
```
**问题**：OUTPUT必须是终点，不能指向其他节点！

### ✅ 正确示例（PCR协议）：
```
NODE (1, DISPENSE, water, 20, DIS1)         # 入口1：无前驱
EDGE (1, 5)
NODE (2, DISPENSE, primer1, 2, DIS2)        # 入口2：无前驱  
EDGE (2, 5)
NODE (3, DISPENSE, primer2, 2, DIS3)        # 入口3：无前驱
EDGE (3, 5)
NODE (4, DISPENSE, templateDNA, 5, DIS4)    # 入口4：无前驱
EDGE (4, 5)
NODE (5, MIX, 4, 5, MIX1)                   # MIX：有4个输入(1,2,3,4)
EDGE (5, 6)
NODE (6, OUTPUT, output, OUT1)              # 出口：无后继
```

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
        基于反馈生成修正的DAG（小循环自纠错）
        
        Args:
            context: 当前上下文
            previous_dag: 之前的DAG文本
            errors: 错误列表
            
        Returns:
            修正后的DAG文本
        """
        # 分析错误类型，提供具体修复指导
        fix_instructions = []
        for error in errors:
            msg = error.get("message", "")
            err_type = error.get("type", "")
            
            # 结构错误：提供具体修复指导
            if "should not have predecessors" in msg and "DISPENSE" in msg:
                fix_instructions.append("FIX: 删除指向DISPENSE节点的EDGE（DISPENSE必须是入口节点，不能有入边）")
            elif "should not have successors" in msg and "OUTPUT" in msg:
                fix_instructions.append("FIX: 删除从OUTPUT节点出发的EDGE（OUTPUT必须是出口节点，不能有出边）")
            elif "should have" in msg and "input" in msg:
                fix_instructions.append(f"FIX: {msg} - 请检查连接关系")
            else:
                fix_instructions.append(f"ERROR: {msg}")
        
        error_text = "\n".join([f"- [{e.get('type')}] {e.get('message')}" for e in errors])
        fix_text = "\n".join([f"- {fix}" for fix in fix_instructions])
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", """你是DMFB协议修正专家。请根据错误信息修正UCR DAG。

【UCR拓扑强制规则】：
1. DISPENSE节点（分配试剂）不能有入边，必须是独立入口
2. MIX/DILUTE节点必须有至少2个入边（合并至少两个来源）
3. OUTPUT节点不能有出边，必须是终点
4. 禁止DISPENSE→DISPENSE的直连边

【常见修复方法】：
- DISPENSE有入边 → 删除指向该DISPENSE的EDGE，让DISPENSE成为独立入口
- MIX输入不足 → 添加更多DISPENSE节点连接到该MIX
- OUTPUT有出边 → 删除从OUTPUT出发的EDGE
- DISPENSE串联 → 改为两个DISPENSE都连到同一个MIX

【参数格式提醒】：
- DISPENSE: (id, DISPENSE, reagent, volume, name) - param1是试剂名，param2是体积
- MIX: (id, MIX, input_count, output_count, name) - param1是输入数，param2是输出数
- DILUTE: (id, DILUTE, input_count, output_count, name) - 同MIX
- DETECT: (id, DETECT, source, time, name) - param1是来源，param2是时间
- OUTPUT: (id, OUTPUT, output, name) - 只有4个参数!"""),
            ("human", f"""原始DAG:
```
{previous_dag}
```

发现的错误:
{error_text}

具体修复指导:
{fix_text}

【修复步骤】：
1. 识别所有违反规则的EDGE
2. 删除错误的EDGE（不要修改NODE定义）
3. 如有需要，添加缺失的EDGE连接
4. 确保最终结构符合UCR拓扑规则

请输出修正后的完整DAG（不要省略任何节点）:
""")
        ])
        
        chain = prompt | self.llm
        response = chain.invoke({})
        
        return self._extract_dag_text(response.content)
    
    def generate_with_feedback_for_verification(self, context: AgentContext,
                                                verification_errors: List[Dict]) -> str:
        """
        基于验证层错误反馈重新生成DAG（大循环后的重新生成）
        
        策略：优先使用规划层生成的ODG，基于ODG进行修正，而不是完全重新生成
        
        Args:
            context: 当前上下文
            verification_errors: 验证层发现的结构错误
            
        Returns:
            重新生成的DAG文本
        """
        self.log("基于验证错误反馈重新生成...")
        
        # 如果有规划层生成的ODG，优先使用ODG进行修正
        if context.odg and isinstance(context.odg, UCRDAG):
            self.log("使用规划层ODG作为基础进行修正...")
            dag = self._fix_dag_based_on_errors(context.odg, verification_errors)
            return dag.to_dag_text()
        
        # 分析错误类型，提供具体修复指导
        fix_instructions = []
        structure_issues = []
        
        for error in verification_errors:
            msg = error.get("message", "")
            
            if "should have at least 2 inputs" in msg:
                # DILUTE/MIX输入不足
                node_type = "MIX/DILUTE"
                if "DILUTE" in msg:
                    node_type = "DILUTE"
                elif "MIX" in msg:
                    node_type = "MIX"
                fix_instructions.append(f"FIX: {node_type}节点需要至少2个输入源。请添加更多的DISPENSE节点，并确保它们都连接到该{node_type}节点。")
                structure_issues.append(f"{node_type}输入不足")
            elif "should not have predecessors" in msg and "DISPENSE" in msg:
                fix_instructions.append("FIX: DISPENSE节点不能有入边。请删除指向DISPENSE的所有EDGE，让DISPENSE成为独立入口。")
                structure_issues.append("DISPENSE有入边")
            elif "should not have successors" in msg and "OUTPUT" in msg:
                fix_instructions.append("FIX: OUTPUT节点不能有出边。请删除从OUTPUT出发的所有EDGE。")
                structure_issues.append("OUTPUT有出边")
            elif "no OUTPUT node" in msg:
                fix_instructions.append("FIX: 缺少OUTPUT节点。请在最后添加一个OUTPUT节点，并连接最后的操作节点到它。")
                structure_issues.append("缺少OUTPUT")
            else:
                fix_instructions.append(f"FIX: {msg}")
        
        error_text = "\n".join([f"- {e.get('message', '')}" for e in verification_errors])
        fix_text = "\n".join([f"- {fix}" for fix in fix_instructions])
        
        # 获取知识包信息
        knowledge = context.knowledge or {}
        protocols = knowledge.get("reference_protocols", [])
        refs_text = ""
        for i, p in enumerate(protocols[:2], 1):
            refs_text += f"\n## 参考协议{i}: {p.get('name', 'Unknown')}\n"
            refs_text += p.get('content', '')[:400] + "\n"
        
        # 构建结构问题提示（避免f-string中的反斜杠问题）
        structure_issues_text = "\n".join([f"- {issue}" for issue in structure_issues])
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", f"""你是DMFB协议设计专家。上一轮生成的DAG有结构错误，请根据错误反馈重新生成正确的DAG。

参考协议示例：
{refs_text}

【UCR拓扑强制规则】（必须严格遵守）：
1. DISPENSE节点（分配试剂）不能有入边，必须是独立入口
2. MIX/DILUTE节点必须有至少2个入边（合并至少两个来源）
3. OUTPUT节点不能有出边，必须是终点
4. 禁止DISPENSE→DISPENSE的直连边

【参数格式规范】（参考示例协议）：
- DISPENSE: (id, DISPENSE, reagent_name, volume, name) - 如(DISPENSE, tris-hcl, 10, DIS1)
- MIX: (id, MIX, input_count, output_count, name) - 如(MIX, 2, 3, MIX1)
- DILUTE: (id, DILUTE, input_count, output_count, name) - 如(DILUTE, 2, 2, DIL1)
- DETECT: (id, DETECT, source, time_param, name) - param1是输入来源，param2是时间
- OUTPUT: (id, OUTPUT, output, name) - 只有4个参数!

【针对本轮错误的特别提醒】：
{structure_issues_text}"""),
            ("human", f"""用户需求: {context.query}

上一轮发现的结构错误:
{error_text}

具体修复要求:
{fix_text}

请重新生成一个完全符合UCR拓扑规则的DAG：
1. 确保所有操作节点都有正确的输入数量
2. 确保DISPENSE是入口，OUTPUT是出口
3. 确保没有违反规则的连接

输出格式：
DAGNAME (ProtocolName)
NODE (id, TYPE, param1, param2, name)
EDGE (source, target)
""")
        ])
        
        chain = prompt | self.llm
        response = chain.invoke({})
        
        return self._extract_dag_text(response.content)
