"""
需求解析Agent
将自然语言转换为操作依赖图(ODG)
"""

import json
import re
from typing import List, Dict, Tuple, Optional
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate

from .base_agent import BaseAgent, AgentContext
from ..models.odg import OperationDependencyGraph, Operation, Constraint, DependencyType


class RequirementAgent(BaseAgent):
    """
    需求解析Agent
    
    职责:
    1. 实体识别: 识别操作、参数、物质等实体
    2. 关系抽取: 抽取实体间的时序和依赖关系
    3. 时序分析: 分析时间约束和顺序
    4. ODG构建: 生成操作依赖图
    """
    
    def __init__(self, llm_model: str = "gpt-4"):
        super().__init__("RequirementAgent", llm_model)
        self.llm = ChatOpenAI(model=llm_model, temperature=0.1)
        
    def execute(self, context: AgentContext) -> AgentContext:
        """
        执行需求解析
        
        Args:
            context: 包含用户查询的上下文
            
        Returns:
            包含ODG的更新上下文
        """
        self.log("开始解析用户需求...")
        
        query = context.query
        
        # 1. 实体识别
        try:
            entities = self._extract_entities(query)
            self.log(f"识别到 {len(entities)} 个实体")
            context.metadata["entities"] = entities
        except Exception as e:
            self.log_error(e, "entity extraction")
            entities = self._fallback_entity_extraction(query)
        
        # 2. 关系抽取
        try:
            relations = self._extract_relations(query, entities)
            self.log(f"抽取到 {len(relations)} 个关系")
            context.metadata["relations"] = relations
        except Exception as e:
            self.log_error(e, "relation extraction")
            relations = []
        
        # 3. 时序分析
        try:
            temporal = self._analyze_temporal(query)
            self.log(f"时序约束: {temporal}")
            context.metadata["temporal"] = temporal
        except Exception as e:
            self.log_error(e, "temporal analysis")
            temporal = {}
        
        # 4. 构建ODG
        try:
            odg = self._build_odg(entities, relations, temporal)
            context.odg = odg
            self.log(f"ODG构建完成: {len(odg.operations)} 个操作, {len(odg.dependencies)} 个依赖")
        except Exception as e:
            self.log_error(e, "ODG building")
            context.errors.append({
                "agent": self.name,
                "error": str(e),
                "stage": "odg_building"
            })
        
        return context
    
    def _extract_entities(self, query: str) -> List[Dict]:
        """
        使用LLM进行实体识别
        
        Args:
            query: 用户输入
            
        Returns:
            实体列表
        """
        prompt = ChatPromptTemplate.from_messages([
            ("system", """你是一个专业的生物实验协议分析专家。
请从用户输入中提取以下类型的实体：

实体类型:
- OPERATION: 操作类型 (如: PCR, 混合, 加热, 检测, 移动, 创建)
- PARAMETER: 参数 (如: 温度, 时间, 循环次数, 位置坐标)
- SUBSTANCE: 物质 (如: 样品, 试剂, 液滴, 混合物)
- EQUIPMENT: 设备 (如: 加热器, 检测器, 混合器)
- LOCATION: 位置 (如: 区域, 坐标)

输出格式:
[
  {"type": "OPERATION", "value": "PCR", "position": 0},
  {"type": "PARAMETER", "subtype": "temperature", "value": "95", "unit": "°C", "position": 15}
]

注意:
- 位置使用字符偏移量
- 参数需要提取数值和单位
- 确保实体不重叠"""),
            ("human", "{query}")
        ])
        
        chain = prompt | self.llm
        response = chain.invoke({"query": query})
        
        try:
            entities = json.loads(response.content)
            if isinstance(entities, dict) and "entities" in entities:
                entities = entities["entities"]
            return entities if isinstance(entities, list) else []
        except json.JSONDecodeError:
            self.log("LLM返回非JSON格式，使用回退方案", "warning")
            return self._fallback_entity_extraction(query)
    
    def _fallback_entity_extraction(self, query: str) -> List[Dict]:
        """
        基于规则的实体识别回退方案
        
        Args:
            query: 用户输入
            
        Returns:
            实体列表
        """
        entities = []
        
        # 操作关键词映射
        operations = {
            "PCR": "PCR", "扩增": "PCR", "循环": "loop",
            "混合": "mix", "merge": "merge", "分裂": "split",
            "加热": "heat", "冷却": "cool", "保温": "hold", "降温": "cool",
            "检测": "sense", "成像": "image", "分析": "analyze",
            "移动": "move", "创建": "create", "生成": "create",
            "合并": "merge", "孵育": "hold", "培养": "hold"
        }
        
        # 提取操作
        for keyword, op_type in operations.items():
            for match in re.finditer(re.escape(keyword), query):
                entities.append({
                    "type": "OPERATION",
                    "value": op_type,
                    "position": match.start()
                })
        
        # 温度模式: 95°C, 55度, 72C, 95摄氏度
        temp_pattern = r'(\d+)\s*[°CcC摄氏]度?'
        for match in re.finditer(temp_pattern, query):
            entities.append({
                "type": "PARAMETER",
                "subtype": "temperature",
                "value": int(match.group(1)),
                "unit": "°C",
                "position": match.start()
            })
        
        # 时间模式: 30秒, 5min, 1小时, 30s, 10分钟
        time_pattern = r'(\d+)\s*(秒|s|分钟|min|小时|h|ms)'
        for match in re.finditer(time_pattern, query):
            entities.append({
                "type": "PARAMETER",
                "subtype": "duration",
                "value": int(match.group(1)),
                "unit": match.group(2),
                "position": match.start()
            })
        
        # 循环次数
        loop_pattern = r'(\d+)\s*个?\s*[循环次轮]'
        for match in re.finditer(loop_pattern, query):
            entities.append({
                "type": "PARAMETER",
                "subtype": "loop_count",
                "value": int(match.group(1)),
                "position": match.start()
            })
        
        # 位置坐标: (10,10), (20, 30)
        coord_pattern = r'\((\d+)\s*,\s*(\d+)\)'
        for match in re.finditer(coord_pattern, query):
            entities.append({
                "type": "LOCATION",
                "value": (int(match.group(1)), int(match.group(2))),
                "position": match.start()
            })
        
        # 去重和排序
        seen = set()
        unique_entities = []
        for e in sorted(entities, key=lambda x: x["position"]):
            key = (e["type"], e.get("value"), e["position"])
            if key not in seen:
                seen.add(key)
                unique_entities.append(e)
        
        return unique_entities
    
    def _extract_relations(self, query: str, entities: List[Dict]) -> List[Dict]:
        """
        抽取实体间关系
        
        Args:
            query: 用户输入
            entities: 已识别的实体
            
        Returns:
            关系列表
        """
        prompt = ChatPromptTemplate.from_messages([
            ("system", """分析以下实体之间的关系：

关系类型:
- SEQUENCE: 顺序关系 (A在B之前执行)
- CONTAIN: 包含关系 (A包含B，如循环包含步骤)
- PARALLEL: 并行关系 (A和B同时执行)
- DEPEND: 依赖关系 (A依赖B的结果)
- MODIFY: 修饰关系 (参数修饰操作)

输出格式:
[
  {"type": "SEQUENCE", "source": "操作A", "target": "操作B", "confidence": 0.9},
  {"type": "CONTAIN", "parent": "循环", "child": "操作C"}
]

注意:
- 基于实体位置和语义推断关系
- 置信度范围0-1"""),
            ("human", "查询: {query}\n实体: {entities}")
        ])
        
        chain = prompt | self.llm
        response = chain.invoke({
            "query": query,
            "entities": json.dumps(entities, ensure_ascii=False, indent=2)
        })
        
        try:
            relations = json.loads(response.content)
            if isinstance(relations, dict) and "relations" in relations:
                relations = relations["relations"]
            return relations if isinstance(relations, list) else []
        except json.JSONDecodeError:
            return []
    
    def _analyze_temporal(self, query: str) -> Dict:
        """
        分析时序约束
        
        Args:
            query: 用户输入
            
        Returns:
            时序约束字典
        """
        temporal = {
            "deadlines": [],
            "durations": [],
            "dependencies": [],
            "repetitions": []
        }
        
        # 截止时间: 在X分钟内完成
        deadline_pattern = r'(\d+)\s*(分钟|min|小时|h)内?完成'
        for match in re.finditer(deadline_pattern, query):
            temporal["deadlines"].append({
                "value": int(match.group(1)),
                "unit": match.group(2)
            })
        
        # 重复次数
        repeat_pattern = r'(\d+)\s*个?\s*[循环次轮]'
        for match in re.finditer(repeat_pattern, query):
            temporal["repetitions"].append({
                "count": int(match.group(1))
            })
        
        return temporal
    
    def _build_odg(self, entities: List[Dict], relations: List[Dict], 
                   temporal: Dict) -> OperationDependencyGraph:
        """
        构建操作依赖图
        
        Args:
            entities: 实体列表
            relations: 关系列表
            temporal: 时序约束
            
        Returns:
            操作依赖图
        """
        odg = OperationDependencyGraph()
        
        # 提取操作实体
        operations = [e for e in entities if e.get("type") == "OPERATION"]
        
        # 创建操作节点
        op_map = {}  # 位置 -> 操作ID
        for i, op_entity in enumerate(operations):
            op = Operation(
                id=f"op_{i}",
                type=op_entity.get("value", "unknown"),
                params={},
                line=op_entity.get("position", 0)
            )
            
            # 查找关联的参数
            for param in entities:
                if param.get("type") == "PARAMETER":
                    # 检查参数是否在操作附近
                    param_pos = param.get("position", 0)
                    op_pos = op_entity.get("position", 0)
                    if abs(param_pos - op_pos) < 50:  # 50字符内
                        subtype = param.get("subtype", "unknown")
                        op.params[subtype] = {
                            "value": param.get("value"),
                            "unit": param.get("unit")
                        }
            
            odg.add_operation(op)
            op_map[op_entity.get("position", i)] = op.id
        
        # 添加依赖边
        for rel in relations:
            rel_type = rel.get("type")
            
            if rel_type == "SEQUENCE":
                source = rel.get("source")
                target = rel.get("target")
                # 查找对应的操作ID
                source_id = self._find_op_by_value(source, odg)
                target_id = self._find_op_by_value(target, odg)
                if source_id and target_id:
                    odg.add_dependency(source_id, target_id, DependencyType.DATA)
            
            elif rel_type == "CONTAIN":
                # 循环包含关系
                parent = rel.get("parent")
                child = rel.get("child")
                # 可以标记为控制依赖
                parent_id = self._find_op_by_value(parent, odg)
                child_id = self._find_op_by_value(child, odg)
                if parent_id and child_id:
                    odg.add_dependency(parent_id, child_id, DependencyType.CONTROL)
        
        # 如果没有明确的关系，按位置顺序添加
        if not relations and len(odg.operations) > 1:
            sorted_ops = sorted(odg.operations, key=lambda x: x.line)
            for i in range(len(sorted_ops) - 1):
                odg.add_dependency(sorted_ops[i].id, sorted_ops[i+1].id, DependencyType.SEQUENCE)
        
        # 添加时序约束
        for deadline in temporal.get("deadlines", []):
            constraint = Constraint(
                type="deadline",
                value=deadline.get("value"),
                unit=deadline.get("unit")
            )
            odg.add_constraint(constraint)
        
        return odg
    
    def _find_op_by_value(self, value: str, odg: OperationDependencyGraph) -> Optional[str]:
        """
        根据值查找操作ID
        
        Args:
            value: 操作值
            odg: 操作依赖图
            
        Returns:
            操作ID或None
        """
        for op in odg.operations:
            if op.type.lower() == value.lower():
                return op.id
        return None
