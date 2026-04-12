"""
基于LLM的意图理解模块

使用大语言模型进行深度的自然语言理解，提取：
1. 操作序列（带顺序和依赖关系）
2. 试剂/样品列表
3. 操作参数（体积、时间、温度等）
4. 用户意图摘要
"""

import json
import re
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, field
from enum import Enum


class OperationType(Enum):
    """操作类型"""
    DISPENSE = "DISPENSE"
    MIX = "MIX"
    DILUTE = "DILUTE"
    SPLIT = "SPLIT"
    DETECT = "DETECT"
    HEAT = "HEAT"
    COOL = "COOL"
    OUTPUT = "OUTPUT"


@dataclass
class Operation:
    """操作定义"""
    type: str
    order: int
    inputs: List[str] = field(default_factory=list)
    outputs: List[str] = field(default_factory=list)
    params: Dict[str, Any] = field(default_factory=dict)
    description: str = ""


@dataclass
class Intent:
    """意图理解结果"""
    original_query: str
    summary: str
    operations: List[Operation]
    reagents: List[str]
    samples: List[str]
    constraints: List[str] = field(default_factory=list)


class LLMIntentUnderstander:
    """
    基于LLM的意图理解器

    使用LangChain调用LLM进行深度语义理解
    """

    def __init__(self, llm_model: str = "moonshot-v1-8k"):
        """
        初始化意图理解器

        Args:
            llm_model: LLM模型名称
        """
        import os
        from langchain_openai import ChatOpenAI

        # 获取API密钥（支持KIMI_API_KEY或OPENAI_API_KEY）
        api_key = os.getenv("KIMI_API_KEY") or os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("未设置API密钥。请设置 KIMI_API_KEY 或 OPENAI_API_KEY 环境变量")

        # 获取base_url
        base_url = os.getenv("OPENAI_API_BASE", "https://api.moonshot.cn/v1")

        self.llm = ChatOpenAI(
            model=llm_model,
            temperature=0.1,  # 低温度确保稳定的结构化输出
            api_key=api_key,
            base_url=base_url
        )

    def understand(self, query: str, previous_errors: List[Dict] = None) -> Intent:
        """
        理解用户意图

        Args:
            query: 用户自然语言查询
            previous_errors: 上一轮的错误反馈（用于改进理解）

        Returns:
            结构化意图对象
        """
        # 构建提示词
        prompt = self._build_prompt(query, previous_errors)

        try:
            # 调用LLM
            response = self.llm.invoke(prompt)
            content = response.content

            # 解析JSON响应
            parsed = self._parse_response(content)

            # 转换为Intent对象
            intent = self._to_intent(parsed, query)

            return intent

        except Exception as e:
            print(f"[IntentUnderstander] LLM理解失败: {e}")
            # 回退到简单的关键词匹配
            return self._fallback_understand(query)

    def _build_prompt(self, query: str, previous_errors: List[Dict] = None) -> str:
        """
        构建提示词

        Args:
            query: 用户查询
            previous_errors: 错误反馈

        Returns:
            完整的提示词文本
        """
        error_context = ""
        if previous_errors:
            error_context = "\n\n【上一轮执行错误反馈】\n"
            for i, error in enumerate(previous_errors, 1):
                msg = error.get("message", "")
                error_context += f"{i}. {msg}\n"
            error_context += "\n请特别注意修正以上问题。"

        return f"""你是一个生物微流控实验协议理解专家。请分析用户的实验描述，提取结构化信息。

【支持的实验操作】
- DISPENSE: 分配试剂（如"加入血清"、"取样"）
- MIX: 混合液滴（如"混合A和B"、"充分混匀"）
- DILUTE: 稀释样品（如"稀释10倍"、"加入缓冲液稀释"）
- SPLIT: 分裂液滴（如"分成两份"、"等分"）
- DETECT: 检测/分析（如"检测浓度"、"测量吸光度"）
- HEAT: 加热（如"加热到95度"、"PCR循环"）
- COOL: 冷却（如"冷却到4度"）
- OUTPUT: 输出结果

【用户描述】
{query}{error_context}

【输出要求】
请以JSON格式输出（不要添加markdown标记）：
{{
    "summary": "用户意图的一句话总结",
    "operations": [
        {{
            "type": "操作类型",
            "order": 1,
            "inputs": ["输入试剂1", "输入试剂2"],
            "description": "操作描述"
        }}
    ],
    "reagents": ["涉及的试剂列表"],
    "samples": ["样品名称列表"],
    "constraints": ["约束条件，如体积、温度、时间等"]
}}

【示例】
输入："混合Plasma和Glucose，然后检测"
输出：{{
    "summary": "混合血浆和葡萄糖后进行检测",
    "operations": [
        {{
            "type": "DISPENSE",
            "order": 1,
            "inputs": ["Plasma"],
            "description": "分配Plasma"
        }},
        {{
            "type": "DISPENSE",
            "order": 2,
            "inputs": ["Glucose"],
            "description": "分配Glucose"
        }},
        {{
            "type": "MIX",
            "order": 3,
            "inputs": ["Plasma", "Glucose"],
            "description": "混合两种试剂"
        }},
        {{
            "type": "DETECT",
            "order": 4,
            "inputs": ["混合物"],
            "description": "检测混合物"
        }}
    ],
    "reagents": ["Plasma", "Glucose"],
    "samples": [],
    "constraints": []
}}

请分析上述用户描述，输出JSON："""

    def _parse_response(self, content: str) -> Dict:
        """
        解析LLM响应

        Args:
            content: LLM返回的文本

        Returns:
            解析后的字典
        """
        # 尝试提取JSON
        # 先尝试找```json ```包裹的内容
        json_match = re.search(r'```(?:json)?\n(.*?)```', content, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
        else:
            # 尝试直接解析整个内容
            json_str = content

        # 清理可能的非JSON内容
        json_str = json_str.strip()

        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            print(f"[IntentUnderstander] JSON解析失败: {e}")
            print(f"内容: {json_str[:200]}...")
            # 尝试修复常见的JSON问题
            return self._repair_json(json_str)

    def _repair_json(self, json_str: str) -> Dict:
        """
        尝试修复不完整的JSON
        """
        try:
            # 尝试找到完整的JSON对象
            match = re.search(r'\{.*\}', json_str, re.DOTALL)
            if match:
                return json.loads(match.group(0))
        except:
            pass

        # 如果都失败，返回基本结构
        return {
            "summary": "解析失败",
            "operations": [],
            "reagents": [],
            "samples": [],
            "constraints": []
        }

    def _to_intent(self, parsed: Dict, query: str) -> Intent:
        """
        将解析结果转换为Intent对象
        """
        operations = []
        for op_data in parsed.get("operations", []):
            op = Operation(
                type=op_data.get("type", "UNKNOWN"),
                order=op_data.get("order", 0),
                inputs=op_data.get("inputs", []),
                outputs=op_data.get("outputs", []),
                params=op_data.get("params", {}),
                description=op_data.get("description", "")
            )
            operations.append(op)

        # 按order排序
        operations.sort(key=lambda x: x.order)

        return Intent(
            original_query=query,
            summary=parsed.get("summary", ""),
            operations=operations,
            reagents=parsed.get("reagents", []),
            samples=parsed.get("samples", []),
            constraints=parsed.get("constraints", [])
        )

    def _fallback_understand(self, query: str) -> Intent:
        """
        回退理解（基于关键词匹配）
        """
        # 简单的关键词匹配作为回退
        keyword_map = {
            "混合": "MIX", "mix": "MIX",
            "稀释": "DILUTE", "dilute": "DILUTE",
            "分裂": "SPLIT", "split": "SPLIT",
            "检测": "DETECT", "detect": "DETECT",
            "PCR": "PCR", "pcr": "PCR",
        }

        operations = []
        reagents = []
        query_lower = query.lower()

        for kw, mapped in keyword_map.items():
            if kw in query_lower:
                operations.append(mapped)

        return Intent(
            original_query=query,
            summary=f"基于关键词匹配: {query}",
            operations=[Operation(type=op, order=i+1, inputs=[], description=op)
                       for i, op in enumerate(operations)],
            reagents=reagents,
            samples=[],
            constraints=[]
        )


# 保持与旧接口兼容的包装函数
def extract_intent(query: str, llm_model: str = "moonshot-v1-8k",
                   previous_errors: List[Dict] = None) -> Dict:
    """
    兼容旧接口的意图提取函数

    Returns:
        与原来格式兼容的字典
    """
    understander = LLMIntentUnderstander(llm_model)
    intent = understander.understand(query, previous_errors)

    # 转换为旧格式
    return {
        "keywords": [op.type for op in intent.operations] + intent.reagents,
        "operations": [op.type for op in intent.operations],
        "reagents": intent.reagents,
        "original_query": query,
        "intent_obj": intent  # 额外的完整对象，供新代码使用
    }


# 测试
def demo():
    """演示用法"""
    understander = LLMIntentUnderstander()

    test_queries = [
        "混合Plasma和Glucose，然后检测",
        "稀释样品两次，然后输出",
        "分裂液滴为两份，分别与不同试剂混合",
        "执行PCR扩增：混合tris-hcl、kcl、bovine和gelatin",
    ]

    for query in test_queries:
        print(f"\n{'='*60}")
        print(f"查询: {query}")
        print('='*60)

        intent = understander.understand(query)

        print(f"意图摘要: {intent.summary}")
        print(f"\n操作序列:")
        for op in intent.operations:
            print(f"  {op.order}. [{op.type}] {op.description}")
            if op.inputs:
                print(f"     输入: {', '.join(op.inputs)}")

        print(f"\n试剂: {intent.reagents}")
        print(f"约束: {intent.constraints}")


if __name__ == "__main__":
    demo()
