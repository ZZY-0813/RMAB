"""
代码生成Agent
合成Biocode程序
"""

import json
import re
from typing import Optional, List, Dict
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate

from .base_agent import BaseAgent, AgentContext


class CodeGenAgent(BaseAgent):
    """
    代码生成Agent
    
    职责:
    1. 基于ODG和知识包构建生成提示
    2. 调用LLM生成Biocode
    3. 提取和格式化生成的代码
    4. 处理迭代修正
    """
    
    def __init__(self, llm_model: str = "gpt-4"):
        super().__init__("CodeGenAgent", llm_model)
        self.llm = ChatOpenAI(model=llm_model, temperature=0.2)
        
    def execute(self, context: AgentContext) -> AgentContext:
        """
        执行代码生成
        
        Args:
            context: 包含ODG和知识包的上下文
            
        Returns:
            包含Biocode的更新上下文
        """
        if not context.odg:
            self.log("ODG为空，无法生成代码", "error")
            context.errors.append({
                "agent": self.name,
                "error": "Missing ODG",
                "stage": "code_generation"
            })
            return context
        
        self.log("开始生成Biocode...")
        
        # 构建生成提示
        prompt = self._build_generation_prompt(context)
        
        # 调用LLM生成
        try:
            chain = prompt | self.llm
            response = chain.invoke({})
            
            # 提取Biocode
            biocode = self._extract_biocode(response.content)
            context.biocode = biocode
            
            self.log(f"生成Biocode完成，长度: {len(biocode)} 字符")
            
        except Exception as e:
            self.log_error(e, "code generation")
            context.errors.append({
                "agent": self.name,
                "error": str(e),
                "stage": "code_generation"
            })
        
        return context
    
    def _build_generation_prompt(self, context: AgentContext) -> ChatPromptTemplate:
        """
        构建生成提示
        
        Args:
            context: 当前上下文
            
        Returns:
            生成提示模板
        """
        # 组装知识上下文
        knowledge_text = self._format_knowledge(context.knowledge)
        
        # 组装ODG描述
        odg_text = self._format_odg(context.odg)
        
        # 组装错误反馈 (如果是迭代修正)
        error_feedback = ""
        if context.verification_result and not context.verification_result.get("passed"):
            errors = context.verification_result.get("errors", [])
            if errors:
                error_feedback = "\n\n## 之前的错误 (需要修正)\n"
                for i, error in enumerate(errors[:3], 1):  # 最多显示3个错误
                    error_feedback += f"{i}. [{error.get('type', 'unknown')}] {error.get('message', '')}\n"
                error_feedback += "\n请修正以上错误，重新生成Biocode。"
        
        system_prompt = f"""你是一个专业的DMFB生物芯片编程专家。
你的任务是根据用户需求和操作依赖图，生成正确、完整的Biocode程序。

## Biocode语法规则

### 基本操作原语
- `create(location)`: 在指定位置创建液滴
  - location: 位置坐标 (x, y)
  - 示例: `droplet d1 = create((10, 10))`

- `move(droplet, location)`: 移动液滴到指定位置
  - droplet: 液滴变量
  - location: 目标位置 (x, y)
  - 示例: `move(d1, (30, 30))`

- `split(droplet, loc1, loc2)`: 分裂液滴为两个
  - droplet: 要分裂的液滴
  - loc1, loc2: 两个目标位置
  - 示例: `split(d1, (15, 15), (25, 15))`

- `merge(d1, d2, location)`: 合并两个液滴
  - d1, d2: 要合并的液滴
  - location: 合并位置
  - 示例: `droplet mixed = merge(d1, d2, (20, 20))`

- `mix(droplet, duration)`: 混合液滴
  - droplet: 液滴变量
  - duration: 混合时间 (如 5s, 1min)
  - 示例: `mix(d1, 5s)`

- `heat(droplet, temperature, duration)`: 加热液滴
  - droplet: 液滴变量
  - temperature: 目标温度 (如 95°C, 60°C)
  - duration: 持续时间
  - 示例: `heat(d1, 95°C, 30s)`

- `cool(droplet, temperature, duration)`: 冷却液滴
  - 示例: `cool(d1, 4°C, 30s)`

- `hold(droplet, temperature, duration)`: 保温
  - 示例: `hold(d1, 37°C, 10min)`

- `sense(droplet, type)`: 检测液滴
  - type: 检测类型 (fluorescence, absorbance, electrochemical)
  - 示例: `sense(d1, fluorescence)`

- `image(droplet)`: 成像
  - 示例: `image(d1)`

### 复合结构
- `seq {{ ... }}`: 顺序执行块
  - 示例: 
    ```
    seq {{
        move(d1, (20, 20))
        heat(d1, 95°C, 30s)
    }}
    ```

- `par {{ ... }}`: 并行执行块
  - 示例:
    ```
    par {{
        heat(d1, 95°C, 30s)
        move(d2, (40, 40))
    }}
    ```

- `if (condition) {{ ... }} else {{ ... }}`: 条件分支
  - 示例:
    ```
    if (temp > 90°C) {{
        cool(d1, 55°C, 30s)
    }} else {{
        heat(d1, 95°C, 30s)
    }}
    ```

- `repeat(n) {{ ... }}`: 循环
  - n: 循环次数
  - 示例:
    ```
    repeat(30) {{
        heat(d1, 95°C, 30s)
        cool(d1, 55°C, 30s)
    }}
    ```

### 资源声明
- `chip name {{ size = (w, h) }}`: 芯片声明
  - 示例: `chip dmfb {{ size = (64, 64) }}`

- `region name = (x1,y1):(x2,y2)`: 区域声明
  - 示例: `region pcr_zone = (20, 20):(40, 40)`

- `module name = type at (x,y)`: 模块声明
  - type: heater, detector, mixer
  - 示例: `module heater1 = heater at (30, 30)`

- `droplet name = create(location)`: 液滴变量声明
  - 示例: `droplet sample = create((10, 10))`

### 时序约束
- `after(op, duration)`: 在操作后等待
- `within(op, duration)`: 操作必须在指定时间内完成
- `deadline(duration)`: 整个协议的截止时间

## 相关原语定义和示例
{knowledge_text}

## 操作依赖图
{odg_text}
{error_feedback}

## 生成要求

1. **语法正确**: 确保所有语句符合Biocode语法
2. **变量声明**: 所有液滴变量必须先声明后使用
3. **时序正确**: 操作顺序必须符合ODG的依赖关系
4. **资源合理**: 合理使用芯片资源，避免冲突
5. **包含注释**: 为关键步骤添加注释说明
6. **完整程序**: 包含芯片声明、资源声明、主程序

请生成完整、可直接编译执行的Biocode程序。
"""

        return ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            ("human", "用户需求: {query}\n\n请生成Biocode程序:")
        ])
    
    def _format_knowledge(self, knowledge: Dict) -> str:
        """
        格式化知识包
        
        Args:
            knowledge: 知识包
            
        Returns:
            格式化的知识文本
        """
        text = ""
        
        # 原语定义
        primitives = knowledge.get("primitives", [])
        if primitives:
            text += "\n### Biocode原语定义\n"
            for prim in primitives[:5]:  # 限制数量
                text += f"\n**{prim.get('name', 'Unknown')}**\n"
                text += f"- 语法: `{prim.get('syntax', '')}`\n"
                text += f"- 说明: {prim.get('description', '')}\n"
        
        # 示例程序
        examples = knowledge.get("examples", [])
        if examples:
            text += "\n### 参考示例\n"
            for example in examples[:2]:  # 限制示例数量
                text += f"\n**{example.get('name', 'Example')}**:\n"
                code = example.get('code', '')
                # 截断过长的代码
                if len(code) > 500:
                    code = code[:500] + "\n... (truncated)"
                text += f"```biocode\n{code}\n```\n"
        
        # 约束规则
        constraints = knowledge.get("constraints", [])
        if constraints:
            text += "\n### 约束规则\n"
            for constraint in constraints[:3]:
                text += f"- {constraint.get('content', '')}\n"
        
        return text
    
    def _format_odg(self, odg) -> str:
        """
        格式化ODG
        
        Args:
            odg: 操作依赖图
            
        Returns:
            格式化的ODG文本
        """
        text = ""
        
        # 操作列表
        text += "\n### 操作序列\n"
        for i, op in enumerate(odg.operations, 1):
            text += f"{i}. **{op.type}**"
            if op.params:
                params_str = ", ".join([f"{k}={v.get('value', '')}{v.get('unit', '')}" 
                                       for k, v in op.params.items()])
                text += f" ({params_str})"
            text += "\n"
        
        # 依赖关系
        if odg.dependencies:
            text += "\n### 依赖关系\n"
            for dep in odg.dependencies:
                source_op = odg.get_operation(dep.source)
                target_op = odg.get_operation(dep.target)
                if source_op and target_op:
                    text += f"- {source_op.type} → {target_op.type} ({dep.type.value})\n"
        
        # 约束
        if odg.constraints:
            text += "\n### 约束\n"
            for constraint in odg.constraints:
                text += f"- {constraint.type}: {constraint.value}{constraint.unit}\n"
        
        return text
    
    def _extract_biocode(self, content: str) -> str:
        """
        从LLM响应中提取Biocode
        
        Args:
            content: LLM响应内容
            
        Returns:
            提取的Biocode
        """
        # 尝试提取代码块
        patterns = [
            r'```biocode\n(.*?)```',  # ```biocode 代码块
            r'```\n(.*?)```',         # ``` 代码块
            r'<biocode>(.*?)</biocode>',  # XML标签
        ]
        
        for pattern in patterns:
            match = re.search(pattern, content, re.DOTALL)
            if match:
                return match.group(1).strip()
        
        # 如果没有代码块，尝试提取以特定关键词开头的部分
        lines = content.split('\n')
        biocode_lines = []
        in_biocode = False
        
        for line in lines:
            # 检测Biocode开始
            if any(keyword in line.lower() for keyword in ['chip', 'droplet', 'create(', 'seq {', 'par {']):
                in_biocode = True
            
            if in_biocode:
                biocode_lines.append(line)
        
        if biocode_lines:
            return '\n'.join(biocode_lines).strip()
        
        # 最后尝试: 返回整个内容
        return content.strip()
    
    def generate_with_feedback(self, context: AgentContext, 
                               previous_code: str, 
                               errors: List[Dict]) -> str:
        """
        基于反馈生成修正代码
        
        Args:
            context: 当前上下文
            previous_code: 之前的代码
            errors: 错误列表
            
        Returns:
            修正后的代码
        """
        # 更新验证结果以触发反馈
        context.verification_result = {
            "passed": False,
            "errors": errors
        }
        context.biocode = previous_code
        
        # 重新生成
        context = self.execute(context)
        
        return context.biocode
