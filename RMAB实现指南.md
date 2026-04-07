# RMAB框架详细实现指南

## 基于RAG与多Agent协同的DMFB生物芯片自然语言编程

---

## 📋 目录

1. [系统概述](#1-系统概述)
2. [技术栈选型](#2-技术栈选型)
3. [项目结构](#3-项目结构)
4. [核心模块实现](#4-核心模块实现)
5. [部署与测试](#5-部署与测试)
6. [完整代码示例](#6-完整代码示例)

---

## 1. 系统概述

### 1.1 架构总览

```
┌─────────────────────────────────────────────────────────────────┐
│                        用户输入层                                │
│              自然语言描述 (如: "执行PCR扩增30循环")               │
└──────────────────────┬──────────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────────┐
│                      自然语言理解层                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │  需求解析   │  │  实体识别   │  │  约束提取   │              │
│  │   Agent     │  │  (NER)      │  │             │              │
│  └──────┬──────┘  └─────────────┘  └─────────────┘              │
│         │                                                       │
│         ▼                                                       │
│  ┌─────────────────────────────────────┐                        │
│  │      操作依赖图 (ODG)               │                        │
│  │  节点: 操作实例  边: 时序约束        │                        │
│  └─────────────────────────────────────┘                        │
└──────────────────────┬──────────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────────┐
│                       知识检索层                                 │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │  稠密检索   │  │  稀疏检索   │  │  混合融合   │              │
│  │  (DPR)      │  │  (BM25)     │  │   (RRF)     │              │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘              │
│         │                │                │                      │
│         └────────────────┴────────────────┘                      │
│                          │                                       │
│                          ▼                                       │
│  ┌─────────────────────────────────────┐                        │
│  │      增强知识包                     │                        │
│  │  Biocode原语 + 示例程序 + 约束规则   │                        │
│  └─────────────────────────────────────┘                        │
└──────────────────────┬──────────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────────┐
│                       代码生成层                                 │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │  代码生成   │  │  验证优化   │  │  迭代修正   │              │
│  │   Agent     │  │   Agent     │  │   循环      │              │
│  └──────┬──────┘  └──────┬──────┘  └─────────────┘              │
│         │                │                                      │
│         │         ┌──────┴──────┐                               │
│         │         │  语法检查   │                               │
│         │         │  调度仿真   │                               │
│         │         │  功能验证   │                               │
│         │         └──────┬──────┘                               │
│         │                │                                      │
│         ▼                ▼                                      │
│  ┌─────────────────────────────────────┐                        │
│  │      可执行Biocode程序              │                        │
│  └─────────────────────────────────────┘                        │
└──────────────────────┬──────────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────────┐
│                       编译输出层                                 │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │  调度优化   │  │  路径规划   │  │  电极控制   │              │
│  │             │  │             │  │   序列      │              │
│  └─────────────┘  └─────────────┘  └─────────────┘              │
└─────────────────────────────────────────────────────────────────┘
```

### 1.2 四Agent协同流程

```
用户输入: "执行30个PCR循环，每个循环包括95°C变性30秒、55°C退火30秒、72°C延伸45秒"
    │
    ▼
┌─────────────────────────────────────────────────────────────┐
│  需求解析Agent                                               │
│  ├── 实体识别: [PCR循环, 30, 95°C, 30秒, 55°C, 72°C, 45秒]   │
│  ├── 关系抽取: 循环→包含→[变性, 退火, 延伸]                  │
│  └── 输出ODG: 循环节点 + 3个温度阶段节点 + 时序边            │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│  知识检索Agent                                               │
│  ├── 检索: "PCR循环" → loop原语模板                          │
│  ├── 检索: "温度控制" → heat/cool原语                        │
│  └── 输出: 增强知识包 (原语定义 + 使用示例)                  │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│  代码生成Agent                                               │
│  ├── 基于ODG和知识包生成Biocode                              │
│  └── 输出: 候选Biocode程序                                   │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│  验证优化Agent                                               │
│  ├── 语法检查: 通过 ✓                                        │
│  ├── 调度仿真: 通过 ✓                                        │
│  └── 输出: 验证通过的Biocode                                 │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. 技术栈选型

### 2.1 核心组件

| 组件 | 技术选型 | 说明 |
|------|----------|------|
| **编程语言** | Python 3.10+ | 主流AI/ML生态 |
| **LLM框架** | LangChain / LlamaIndex | Agent编排与RAG实现 |
| **大模型** | GPT-4 / Qwen2.5 / DeepSeek | 代码生成与理解 |
| **向量数据库** | ChromaDB / Milvus | 原语库存储与检索 |
| **嵌入模型** | Sentence-BERT / BGE | 文本向量化 |
| **Web框架** | FastAPI | API服务 |
| **前端** | React + TypeScript | 用户界面 |
| **工作流引擎** | CrewAI / AutoGen | 多Agent协调 |
| **仿真器** | OpenDROPLET 2.0 (Java) | DMFB物理仿真 |

### 2.2 依赖库

```txt
# 核心依赖
langchain>=0.1.0
langchain-openai>=0.0.5
langchain-community>=0.0.20
chromadb>=0.4.0
sentence-transformers>=2.2.0

# LLM支持
openai>=1.0.0
transformers>=4.35.0
torch>=2.0.0

# Web服务
fastapi>=0.104.0
uvicorn>=0.24.0
pydantic>=2.5.0

# 数据处理
numpy>=1.24.0
pandas>=2.0.0
networkx>=3.2.0

# 工具库
python-dotenv>=1.0.0
pyyaml>=6.0.1
rich>=13.7.0
```

---

## 3. 项目结构

```
rmab-framework/
├── README.md
├── requirements.txt
├── .env
├── config/
│   ├── config.yaml          # 主配置文件
│   ├── biocode_grammar.json # Biocode语法定义
│   └── agents_config.yaml   # Agent配置
├── src/
│   ├── __init__.py
│   ├── main.py              # 入口程序
│   ├── api.py               # FastAPI服务
│   ├── agents/              # Agent实现
│   │   ├── __init__.py
│   │   ├── base_agent.py    # Agent基类
│   │   ├── requirement_agent.py
│   │   ├── retrieval_agent.py
│   │   ├── codegen_agent.py
│   │   └── verification_agent.py
│   ├── biocode/             # Biocode语言
│   │   ├── __init__.py
│   │   ├── parser.py        # 语法解析器
│   │   ├── compiler.py      # 编译器
│   │   ├── scheduler.py     # 调度器
│   │   └── router.py        # 路径规划
│   ├── rag/                 # RAG系统
│   │   ├── __init__.py
│   │   ├── vector_store.py  # 向量存储
│   │   ├── retriever.py     # 检索器
│   │   └── embedder.py      # 嵌入模型
│   ├── models/              # 数据模型
│   │   ├── __init__.py
│   │   ├── odg.py           # 操作依赖图
│   │   ├── constraints.py   # 约束模型
│   │   └── biocode.py       # Biocode模型
│   └── utils/               # 工具函数
│       ├── __init__.py
│       ├── logger.py
│       └── helpers.py
├── knowledge_base/          # 知识库
│   ├── primitives/          # Biocode原语
│   ├── examples/            # 示例程序
│   └── constraints/         # 约束规则
├── tests/                   # 测试
│   ├── test_agents.py
│   ├── test_compiler.py
│   └── test_end_to_end.py
├── frontend/                # 前端界面
│   ├── package.json
│   ├── src/
│   └── public/
└── scripts/                 # 部署脚本
    ├── setup.sh
    └── deploy.sh
```

---

## 4. 核心模块实现

### 4.1 Biocode DSL设计

#### 4.1.1 语法定义 (EBNF)

```ebnf
BiocodeProgram ::= StatementList

StatementList ::= Statement { Statement }

Statement ::= PrimitiveOp
            | CompoundOp
            | ResourceDecl
            | ConstraintDecl

PrimitiveOp ::= FluidOp | ThermalOp | DetectionOp

FluidOp ::= "create" "(" Location ")"
          | "move" "(" DropletRef "," Location ")"
          | "split" "(" DropletRef "," Location "," Location ")"
          | "merge" "(" DropletRef "," DropletRef "," Location ")"
          | "mix" "(" DropletRef "," Duration ")"

ThermalOp ::= "heat" "(" DropletRef "," Temperature "," Duration ")"
            | "cool" "(" DropletRef "," Temperature "," Duration ")"
            | "hold" "(" DropletRef "," Temperature "," Duration ")"

DetectionOp ::= "sense" "(" DropletRef "," DetectionType ")"
              | "image" "(" DropletRef ")"
              | "analyze" "(" DropletRef "," AnalysisType ")"

CompoundOp ::= SequentialBlock
             | ParallelBlock
             | ConditionalBlock
             | LoopBlock

SequentialBlock ::= "seq" "{" StatementList "}"

ParallelBlock ::= "par" "{" StatementList "}"

ConditionalBlock ::= "if" "(" Condition ")" "{" StatementList "}"
                   [ "else" "{" StatementList "}" ]

LoopBlock ::= "repeat" "(" Integer ")" "{" StatementList "}"
            | "while" "(" Condition ")" "{" StatementList "}"

ResourceDecl ::= "chip" Identifier "{" ChipSpec "}"
               | "region" Identifier "=" Location ":" Location
               | "module" Identifier "=" ModuleType "at" Location

ConstraintDecl ::= "after" "(" OperationRef "," Duration ")"
                 | "within" "(" OperationRef "," Duration ")"
                 | "deadline" "(" Duration ")"

(* 辅助定义 *)
Location ::= "(" Integer "," Integer ")"
DropletRef ::= Identifier
Temperature ::= Integer "°C" | Integer "C"
Duration ::= Integer ("s" | "ms" | "min")
DetectionType ::= "fluorescence" | "absorbance" | "electrochemical"
AnalysisType ::= "quantification" | "classification"
ChipSpec ::= "size" "=" "(" Integer "," Integer ")"
ModuleType ::= "heater" | "detector" | "mixer"
Condition ::= Comparison | BooleanExpr
```

#### 4.1.2 Biocode示例

```biocode
// PCR扩增协议
chip dmfb_chip {
    size = (64, 64)
}

region sample_zone = (10, 10):(20, 20)
region reagent_zone = (30, 10):(40, 20)
region pcr_zone = (25, 30):(35, 40)

module heater1 = heater at (28, 32)
module heater2 = heater at (32, 32)
module detector1 = detector at (30, 35)

// 创建样品和试剂液滴
droplet sample = create(sample_zone.center)
droplet reagent = create(reagent_zone.center)

// 混合样品和试剂
seq {
    move(sample, pcr_zone.center)
    move(reagent, pcr_zone.center)
    droplet mixture = merge(sample, reagent, pcr_zone.center)
    mix(mixture, 5s)
    
    // PCR循环
    repeat(30) {
        par {
            // 变性阶段
            heat(mixture, 95°C, 30s)
        }
        
        par {
            // 退火阶段
            cool(mixture, 55°C, 30s)
        }
        
        par {
            // 延伸阶段
            heat(mixture, 72°C, 45s)
        }
    }
    
    // 最终检测
    sense(mixture, fluorescence)
    image(mixture)
}

// 时序约束
after(create(sample), 0s)
deadline(90min)
```

### 4.2 四Agent协同架构

#### 4.2.1 Agent基类

```python
# src/agents/base_agent.py
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from dataclasses import dataclass
import logging

@dataclass
class AgentContext:
    """Agent上下文"""
    query: str
    odg: Optional[Any] = None
    knowledge: Optional[Dict] = None
    biocode: Optional[str] = None
    verification_result: Optional[Dict] = None
    iteration: int = 0
    max_iterations: int = 3

class BaseAgent(ABC):
    """Agent基类"""
    
    def __init__(self, name: str, llm_model: str = "gpt-4"):
        self.name = name
        self.llm_model = llm_model
        self.logger = logging.getLogger(name)
        
    @abstractmethod
    def execute(self, context: AgentContext) -> AgentContext:
        """执行Agent任务"""
        pass
    
    def log(self, message: str):
        self.logger.info(f"[{self.name}] {message}")
```

#### 4.2.2 需求解析Agent

```python
# src/agents/requirement_agent.py
from typing import List, Dict, Tuple
import json
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from .base_agent import BaseAgent, AgentContext
from ..models.odg import OperationDependencyGraph, Operation, Constraint

class RequirementAgent(BaseAgent):
    """需求解析Agent: 将自然语言转换为ODG"""
    
    def __init__(self, llm_model: str = "gpt-4"):
        super().__init__("RequirementAgent", llm_model)
        self.llm = ChatOpenAI(model=llm_model, temperature=0.1)
        
    def execute(self, context: AgentContext) -> AgentContext:
        self.log("开始解析用户需求...")
        
        # 1. 实体识别
        entities = self._extract_entities(context.query)
        self.log(f"识别到实体: {entities}")
        
        # 2. 关系抽取
        relations = self._extract_relations(context.query, entities)
        self.log(f"抽取到关系: {relations}")
        
        # 3. 时序分析
        temporal = self._analyze_temporal(context.query)
        self.log(f"时序约束: {temporal}")
        
        # 4. 构建ODG
        odg = self._build_odg(entities, relations, temporal)
        context.odg = odg
        
        self.log("ODG构建完成")
        return context
    
    def _extract_entities(self, query: str) -> List[Dict]:
        """使用LLM进行实体识别"""
        prompt = ChatPromptTemplate.from_messages([
            ("system", """你是一个专业的生物实验协议分析专家。
请从用户输入中提取以下类型的实体：
- OPERATION: 操作类型 (如: PCR, 混合, 加热, 检测)
- PARAMETER: 参数 (如: 温度, 时间, 循环次数)
- SUBSTANCE: 物质 (如: 样品, 试剂, 液滴)
- EQUIPMENT: 设备 (如: 加热器, 检测器)
- LOCATION: 位置 (如: 区域, 坐标)

以JSON格式返回: [{"type": "...", "value": "...", "position": ...}]"""),
            ("human", "{query}")
        ])
        
        chain = prompt | self.llm
        response = chain.invoke({"query": query})
        
        try:
            return json.loads(response.content)
        except:
            return self._fallback_entity_extraction(query)
    
    def _fallback_entity_extraction(self, query: str) -> List[Dict]:
        """基于规则的实体识别回退方案"""
        entities = []
        
        # 操作关键词
        operations = {
            "PCR": "PCR", "扩增": "PCR", "循环": "loop",
            "混合": "mix", "merge": "merge", "分裂": "split",
            "加热": "heat", "冷却": "cool", "保温": "hold",
            "检测": "sense", "成像": "image", "分析": "analyze",
            "移动": "move", "创建": "create"
        }
        
        # 参数模式
        import re
        
        # 温度模式: 95°C, 55度, 72C
        temp_pattern = r'(\d+)\s*[°CcC]'
        temps = re.findall(temp_pattern, query)
        for temp in temps:
            entities.append({"type": "PARAMETER", "subtype": "temperature", "value": int(temp)})
        
        # 时间模式: 30秒, 5min, 1小时
        time_pattern = r'(\d+)\s*(秒|s|分钟|min|小时|h)'
        times = re.findall(time_pattern, query)
        for time_val, unit in times:
            entities.append({"type": "PARAMETER", "subtype": "duration", "value": int(time_val), "unit": unit})
        
        # 循环次数
        loop_pattern = r'(\d+)\s*个?\s*循环'
        loops = re.findall(loop_pattern, query)
        for loop in loops:
            entities.append({"type": "PARAMETER", "subtype": "loop_count", "value": int(loop)})
        
        return entities
    
    def _extract_relations(self, query: str, entities: List[Dict]) -> List[Dict]:
        """抽取实体间关系"""
        prompt = ChatPromptTemplate.from_messages([
            ("system", """分析以下实体之间的关系：
- SEQUENCE: 顺序关系 (A在B之前)
- CONTAIN: 包含关系 (A包含B)
- PARALLEL: 并行关系 (A和B同时执行)
- DEPEND: 依赖关系 (A依赖B)

以JSON格式返回: [{"type": "...", "source": "...", "target": "..."}]"""),
            ("human", "查询: {query}\n实体: {entities}")
        ])
        
        chain = prompt | self.llm
        response = chain.invoke({"query": query, "entities": json.dumps(entities, ensure_ascii=False)})
        
        try:
            return json.loads(response.content)
        except:
            return []
    
    def _analyze_temporal(self, query: str) -> Dict:
        """分析时序约束"""
        temporal = {
            "deadlines": [],
            "durations": [],
            "dependencies": []
        }
        
        import re
        
        # 截止时间
        deadline_pattern = r'(\d+)\s*(分钟|min|小时|h)内完成'
        deadlines = re.findall(deadline_pattern, query)
        for val, unit in deadlines:
            temporal["deadlines"].append({"value": int(val), "unit": unit})
        
        return temporal
    
    def _build_odg(self, entities: List[Dict], relations: List[Dict], 
                   temporal: Dict) -> OperationDependencyGraph:
        """构建操作依赖图"""
        odg = OperationDependencyGraph()
        
        # 创建操作节点
        for entity in entities:
            if entity.get("type") == "OPERATION":
                op = Operation(
                    id=f"op_{len(odg.operations)}",
                    type=entity.get("value"),
                    params={}
                )
                odg.add_operation(op)
        
        # 添加依赖边
        for rel in relations:
            if rel.get("type") == "SEQUENCE":
                odg.add_dependency(rel["source"], rel["target"])
        
        return odg
```

#### 4.2.3 知识检索Agent

```python
# src/agents/retrieval_agent.py
from typing import List, Dict, Tuple
import numpy as np
from .base_agent import BaseAgent, AgentContext
from ..rag.retriever import HybridRetriever

class RetrievalAgent(BaseAgent):
    """知识检索Agent: RAG检索增强"""
    
    def __init__(self, llm_model: str = "gpt-4"):
        super().__init__("RetrievalAgent", llm_model)
        self.retriever = HybridRetriever()
        
    def execute(self, context: AgentContext) -> AgentContext:
        self.log("开始检索相关知识...")
        
        # 1. 从ODG提取检索关键词
        keywords = self._extract_keywords(context.odg)
        self.log(f"检索关键词: {keywords}")
        
        # 2. 混合检索
        retrieved_docs = []
        for keyword in keywords:
            docs = self.retriever.hybrid_search(
                query=keyword,
                top_k=5,
                dense_weight=0.5,
                sparse_weight=0.3
            )
            retrieved_docs.extend(docs)
        
        # 3. 去重和重排序
        unique_docs = self._deduplicate(retrieved_docs)
        ranked_docs = self._rerank(unique_docs, context.query)
        
        # 4. 组装知识包
        knowledge_package = {
            "primitives": [doc for doc in ranked_docs if doc["type"] == "primitive"],
            "examples": [doc for doc in ranked_docs if doc["type"] == "example"],
            "constraints": [doc for doc in ranked_docs if doc["type"] == "constraint"],
            "total_docs": len(ranked_docs)
        }
        
        context.knowledge = knowledge_package
        self.log(f"检索到 {len(ranked_docs)} 条相关知识")
        
        return context
    
    def _extract_keywords(self, odg) -> List[str]:
        """从ODG提取检索关键词"""
        keywords = []
        
        # 提取操作类型
        for op in odg.operations:
            keywords.append(op.type)
        
        # 提取参数
        for op in odg.operations:
            for param_name, param_value in op.params.items():
                keywords.append(f"{param_name}:{param_value}")
        
        return list(set(keywords))
    
    def _deduplicate(self, docs: List[Dict]) -> List[Dict]:
        """去重"""
        seen = set()
        unique = []
        for doc in docs:
            doc_id = doc.get("id", doc.get("content", "")[:50])
            if doc_id not in seen:
                seen.add(doc_id)
                unique.append(doc)
        return unique
    
    def _rerank(self, docs: List[Dict], query: str) -> List[Dict]:
        """重排序"""
        # 使用交叉编码器进行精排
        scores = []
        for doc in docs:
            # 简化的重排序逻辑
            score = self._calculate_relevance(doc, query)
            scores.append((doc, score))
        
        # 按分数排序
        scores.sort(key=lambda x: x[1], reverse=True)
        return [doc for doc, _ in scores[:10]]  # 取Top-10
    
    def _calculate_relevance(self, doc: Dict, query: str) -> float:
        """计算相关性分数"""
        content = doc.get("content", "")
        
        # 关键词匹配
        score = 0.0
        query_words = set(query.lower().split())
        content_words = set(content.lower().split())
        
        overlap = query_words & content_words
        score += len(overlap) / len(query_words) if query_words else 0
        
        # 类型加分
        if doc.get("type") == "example":
            score += 0.2
        
        return score
```

#### 4.2.4 代码生成Agent

```python
# src/agents/codegen_agent.py
from typing import Optional
import json
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from .base_agent import BaseAgent, AgentContext

class CodeGenAgent(BaseAgent):
    """代码生成Agent: 合成Biocode"""
    
    def __init__(self, llm_model: str = "gpt-4"):
        super().__init__("CodeGenAgent", llm_model)
        self.llm = ChatOpenAI(model=llm_model, temperature=0.2)
        
    def execute(self, context: AgentContext) -> AgentContext:
        self.log("开始生成Biocode...")
        
        # 构建生成提示
        prompt = self._build_generation_prompt(context)
        
        # 调用LLM生成
        chain = prompt | self.llm
        response = chain.invoke({})
        
        # 提取Biocode
        biocode = self._extract_biocode(response.content)
        context.biocode = biocode
        
        self.log(f"生成Biocode完成，长度: {len(biocode)} 字符")
        return context
    
    def _build_generation_prompt(self, context: AgentContext) -> ChatPromptTemplate:
        """构建生成提示"""
        
        # 组装知识上下文
        knowledge_text = self._format_knowledge(context.knowledge)
        
        # 组装ODG描述
        odg_text = self._format_odg(context.odg)
        
        system_prompt = f"""你是一个专业的DMFB生物芯片编程专家。
你的任务是根据用户需求和操作依赖图，生成正确的Biocode程序。

## Biocode语法规则

### 基本操作
- create(location): 在指定位置创建液滴
- move(droplet, location): 移动液滴
- split(droplet, loc1, loc2): 分裂液滴
- merge(d1, d2, location): 合并液滴
- mix(droplet, duration): 混合液滴
- heat(droplet, temp, duration): 加热
- cool(droplet, temp, duration): 冷却
- hold(droplet, temp, duration): 保温
- sense(droplet, type): 检测
- image(droplet): 成像

### 复合结构
- seq {{ ... }}: 顺序执行
- par {{ ... }}: 并行执行
- if (condition) {{ ... }} else {{ ... }}: 条件分支
- repeat(n) {{ ... }}: 循环

### 资源声明
- chip name {{ size = (w, h) }}
- region name = (x1,y1):(x2,y2)
- module name = type at (x,y)

## 相关原语定义
{knowledge_text}

## 操作依赖图
{odg_text}

请生成完整、语法正确的Biocode程序。确保：
1. 所有变量先声明后使用
2. 时序约束正确表达
3. 资源使用不冲突
4. 包含必要的注释
"""

        return ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            ("human", "用户需求: {query}\n\n请生成Biocode程序:")
        ])
    
    def _format_knowledge(self, knowledge: dict) -> str:
        """格式化知识包"""
        text = ""
        
        # 原语
        for prim in knowledge.get("primitives", []):
            text += f"\n### {prim.get('name', 'Unknown')}\n"
            text += f"语法: {prim.get('syntax', '')}\n"
            text += f"说明: {prim.get('description', '')}\n"
        
        # 示例
        for example in knowledge.get("examples", [])[:2]:  # 限制示例数量
            text += f"\n### 示例: {example.get('name', '')}\n"
            text += f"```biocode\n{example.get('code', '')}\n```\n"
        
        return text
    
    def _format_odg(self, odg) -> str:
        """格式化ODG"""
        text = "操作序列:\n"
        for i, op in enumerate(odg.operations):
            text += f"{i+1}. {op.type}"
            if op.params:
                text += f" ({op.params})"
            text += "\n"
        
        text += "\n依赖关系:\n"
        for dep in odg.dependencies:
            text += f"- {dep.source} -> {dep.target}\n"
        
        return text
    
    def _extract_biocode(self, content: str) -> str:
        """从LLM响应中提取Biocode"""
        # 尝试提取代码块
        import re
        
        # 查找 ```biocode 或 ``` 代码块
        patterns = [
            r'```biocode\n(.*?)```',
            r'```\n(.*?)```',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, content, re.DOTALL)
            if match:
                return match.group(1).strip()
        
        # 如果没有代码块，返回整个内容
        return content.strip()
```

#### 4.2.5 验证优化Agent

```python
# src/agents/verification_agent.py
from typing import Dict, List, Tuple
from .base_agent import BaseAgent, AgentContext
from ..biocode.parser import BiocodeParser
from ..biocode.compiler import BiocodeCompiler
from ..biocode.scheduler import Scheduler

class VerificationAgent(BaseAgent):
    """验证优化Agent: 验证Biocode正确性"""
    
    def __init__(self, llm_model: str = "gpt-4"):
        super().__init__("VerificationAgent", llm_model)
        self.parser = BiocodeParser()
        self.compiler = BiocodeCompiler()
        self.scheduler = Scheduler()
        
    def execute(self, context: AgentContext) -> AgentContext:
        self.log("开始验证Biocode...")
        
        biocode = context.biocode
        verification_result = {
            "passed": True,
            "errors": [],
            "warnings": [],
            "metrics": {}
        }
        
        # 1. 语法检查
        syntax_ok, syntax_errors = self._check_syntax(biocode)
        if not syntax_ok:
            verification_result["passed"] = False
            verification_result["errors"].extend(syntax_errors)
            self.log(f"语法检查失败: {len(syntax_errors)} 个错误")
        else:
            self.log("语法检查通过 ✓")
        
        # 2. 语义检查
        if syntax_ok:
            semantic_ok, semantic_errors = self._check_semantic(biocode)
            if not semantic_ok:
                verification_result["passed"] = False
                verification_result["errors"].extend(semantic_errors)
                self.log(f"语义检查失败: {len(semantic_errors)} 个错误")
            else:
                self.log("语义检查通过 ✓")
        
        # 3. 调度可行性检查
        if verification_result["passed"]:
            schedule_ok, schedule_result = self._check_schedule(biocode)
            if not schedule_ok:
                verification_result["passed"] = False
                verification_result["errors"].append({
                    "type": "schedule",
                    "message": schedule_result.get("error", "调度失败")
                })
                self.log("调度检查失败")
            else:
                verification_result["metrics"]["schedule_length"] = schedule_result.get("length")
                verification_result["metrics"]["resource_utilization"] = schedule_result.get("utilization")
                self.log("调度检查通过 ✓")
        
        # 4. 资源冲突检查
        if verification_result["passed"]:
            conflict_ok, conflicts = self._check_resource_conflicts(biocode)
            if not conflict_ok:
                verification_result["warnings"].extend([
                    {"type": "conflict", "message": c} for c in conflicts
                ])
                self.log(f"发现 {len(conflicts)} 个资源冲突警告")
        
        context.verification_result = verification_result
        
        if verification_result["passed"]:
            self.log("验证全部通过 ✓")
        else:
            self.log(f"验证失败: {len(verification_result['errors'])} 个错误")
        
        return context
    
    def _check_syntax(self, biocode: str) -> Tuple[bool, List[Dict]]:
        """语法检查"""
        try:
            ast = self.parser.parse(biocode)
            return True, []
        except Exception as e:
            return False, [{"type": "syntax", "message": str(e)}]
    
    def _check_semantic(self, biocode: str) -> Tuple[bool, List[Dict]]:
        """语义检查"""
        errors = []
        
        try:
            ast = self.parser.parse(biocode)
            
            # 检查变量声明
            declared_vars = set()
            used_vars = set()
            
            def collect_vars(node, is_decl=False):
                if node["type"] == "variable_decl":
                    declared_vars.add(node["name"])
                elif node["type"] == "variable_ref":
                    used_vars.add(node["name"])
                
                for child in node.get("children", []):
                    collect_vars(child)
            
            collect_vars(ast)
            
            # 检查未声明变量
            undeclared = used_vars - declared_vars
            for var in undeclared:
                errors.append({
                    "type": "semantic",
                    "message": f"变量 '{var}' 未声明"
                })
            
            # 检查重复声明
            # ...
            
        except Exception as e:
            errors.append({"type": "semantic", "message": str(e)})
        
        return len(errors) == 0, errors
    
    def _check_schedule(self, biocode: str) -> Tuple[bool, Dict]:
        """调度可行性检查"""
        try:
            ast = self.parser.parse(biocode)
            schedule = self.scheduler.schedule(ast)
            
            return True, {
                "length": schedule.length,
                "utilization": schedule.resource_utilization
            }
        except Exception as e:
            return False, {"error": str(e)}
    
    def _check_resource_conflicts(self, biocode: str) -> Tuple[bool, List[str]]:
        """资源冲突检查"""
        conflicts = []
        
        try:
            ast = self.parser.parse(biocode)
            # 冲突检测逻辑
            # ...
            
        except Exception as e:
            conflicts.append(str(e))
        
        return len(conflicts) == 0, conflicts
```

### 4.3 RAG检索增强系统

#### 4.3.1 向量存储

```python
# src/rag/vector_store.py
import chromadb
from chromadb.config import Settings
from typing import List, Dict, Optional
import json

class VectorStore:
    """向量存储管理"""
    
    def __init__(self, collection_name: str = "biocode_kb", persist_dir: str = "./chroma_db"):
        self.client = chromadb.Client(Settings(
            chroma_db_impl="duckdb+parquet",
            persist_directory=persist_dir
        ))
        
        # 获取或创建集合
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )
    
    def add_documents(self, documents: List[Dict]):
        """添加文档到向量存储"""
        ids = [doc["id"] for doc in documents]
        texts = [doc["content"] for doc in documents]
        embeddings = [doc.get("embedding") for doc in documents]
        metadatas = [{k: v for k, v in doc.items() if k not in ["id", "content", "embedding"]} 
                     for doc in documents]
        
        self.collection.add(
            ids=ids,
            documents=texts,
            embeddings=embeddings if embeddings[0] is not None else None,
            metadatas=metadatas
        )
    
    def search(self, query_embedding: List[float], top_k: int = 5) -> List[Dict]:
        """向量相似度搜索"""
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k
        )
        
        documents = []
        for i in range(len(results["ids"][0])):
            doc = {
                "id": results["ids"][0][i],
                "content": results["documents"][0][i],
                "metadata": results["metadatas"][0][i],
                "distance": results["distances"][0][i]
            }
            documents.append(doc)
        
        return documents
    
    def persist(self):
        """持久化存储"""
        self.client.persist()
```

#### 4.3.2 混合检索器

```python
# src/rag/retriever.py
from typing import List, Dict
import numpy as np
from rank_bm25 import BM25Okapi
from .vector_store import VectorStore
from .embedder import Embedder

class HybridRetriever:
    """混合检索器: 稠密检索 + 稀疏检索"""
    
    def __init__(self):
        self.vector_store = VectorStore()
        self.embedder = Embedder()
        self.bm25 = None
        self.corpus = []
        
    def build_index(self, documents: List[Dict]):
        """构建索引"""
        # 1. 向量索引
        docs_with_embeddings = []
        for doc in documents:
            embedding = self.embedder.encode(doc["content"])
            doc["embedding"] = embedding
            docs_with_embeddings.append(doc)
        
        self.vector_store.add_documents(docs_with_embeddings)
        
        # 2. BM25索引
        self.corpus = [doc["content"] for doc in documents]
        tokenized_corpus = [doc.split() for doc in self.corpus]
        self.bm25 = BM25Okapi(tokenized_corpus)
        
        # 3. 保存文档ID映射
        self.doc_ids = [doc["id"] for doc in documents]
    
    def hybrid_search(self, query: str, top_k: int = 5, 
                      dense_weight: float = 0.5,
                      sparse_weight: float = 0.3) -> List[Dict]:
        """混合检索"""
        
        # 1. 稠密检索
        query_embedding = self.embedder.encode(query)
        dense_results = self.vector_store.search(query_embedding, top_k=top_k*2)
        
        # 2. 稀疏检索 (BM25)
        tokenized_query = query.split()
        bm25_scores = self.bm25.get_scores(tokenized_query)
        
        # 获取Top-K稀疏结果
        sparse_indices = np.argsort(bm25_scores)[-top_k*2:][::-1]
        sparse_results = []
        for idx in sparse_indices:
            if idx < len(self.corpus):
                sparse_results.append({
                    "id": self.doc_ids[idx],
                    "content": self.corpus[idx],
                    "score": bm25_scores[idx]
                })
        
        # 3. 融合排序 (Reciprocal Rank Fusion)
        fused_results = self._reciprocal_rank_fusion(
            dense_results, sparse_results, 
            dense_weight, sparse_weight
        )
        
        return fused_results[:top_k]
    
    def _reciprocal_rank_fusion(self, dense_results: List[Dict], 
                                 sparse_results: List[Dict],
                                 dense_weight: float,
                                 sparse_weight: float,
                                 k: int = 60) -> List[Dict]:
        """倒数排名融合"""
        scores = {}
        
        # 稠密检索得分
        for rank, doc in enumerate(dense_results):
            doc_id = doc["id"]
            scores[doc_id] = scores.get(doc_id, 0) + dense_weight / (k + rank + 1)
            scores[doc_id] += doc.get("distance", 0) * 0.2  # 距离加分
        
        # 稀疏检索得分
        for rank, doc in enumerate(sparse_results):
            doc_id = doc["id"]
            scores[doc_id] = scores.get(doc_id, 0) + sparse_weight / (k + rank + 1)
        
        # 组装结果
        fused = []
        for doc_id, score in sorted(scores.items(), key=lambda x: x[1], reverse=True):
            # 查找完整文档
            doc = next((d for d in dense_results + sparse_results if d["id"] == doc_id), None)
            if doc:
                doc["fusion_score"] = score
                fused.append(doc)
        
        return fused
```

#### 4.3.3 嵌入模型

```python
# src/rag/embedder.py
from sentence_transformers import SentenceTransformer
from typing import List
import numpy as np

class Embedder:
    """文本嵌入模型"""
    
    def __init__(self, model_name: str = "BAAI/bge-large-zh-v1.5"):
        """
        推荐模型:
        - BAAI/bge-large-zh-v1.5 (中文)
        - sentence-transformers/all-MiniLM-L6-v2 (英文)
        - BAAI/bge-m3 (多语言)
        """
        self.model = SentenceTransformer(model_name)
    
    def encode(self, text: str) -> List[float]:
        """编码单个文本"""
        embedding = self.model.encode(text, normalize_embeddings=True)
        return embedding.tolist()
    
    def encode_batch(self, texts: List[str]) -> List[List[float]]:
        """批量编码"""
        embeddings = self.model.encode(texts, normalize_embeddings=True)
        return embeddings.tolist()
```

### 4.4 调度与路径规划

#### 4.4.1 分层调度器

```python
# src/biocode/scheduler.py
from typing import List, Dict, Tuple, Set
import heapq
from dataclasses import dataclass, field
from ..models.odg import OperationDependencyGraph, Operation

@dataclass
class Schedule:
    """调度结果"""
    operations: List[Tuple[str, int, int]] = field(default_factory=list)  # (op_id, start, end)
    length: int = 0
    resource_utilization: float = 0.0
    
@dataclass
class Resource:
    """资源"""
    id: str
    type: str
    location: Tuple[int, int]
    available_at: int = 0

class Scheduler:
    """分层调度器"""
    
    def __init__(self, chip_width: int = 64, chip_height: int = 64):
        self.chip_width = chip_width
        self.chip_height = chip_height
        self.resources: Dict[str, Resource] = {}
        
    def schedule(self, odg: OperationDependencyGraph) -> Schedule:
        """主调度函数"""
        # 1. 高层调度: 生成粗粒度调度草图
        high_level_schedule = self._high_level_schedule(odg)
        
        # 2. 低层调度: 细化为可执行时序
        low_level_schedule = self._low_level_schedule(high_level_schedule, odg)
        
        # 3. 路径规划
        final_schedule = self._path_planning(low_level_schedule, odg)
        
        return final_schedule
    
    def _high_level_schedule(self, odg: OperationDependencyGraph) -> Dict:
        """高层调度: 基于优先级分组"""
        # 计算操作优先级
        priorities = self._calculate_priorities(odg)
        
        # 基于优先级分组
        groups = []
        current_group = []
        
        for op in sorted(odg.operations, key=lambda x: priorities[x.id], reverse=True):
            # 检查是否可以并行
            can_parallel = self._can_parallel(op, current_group, odg)
            
            if can_parallel:
                current_group.append(op)
            else:
                if current_group:
                    groups.append(current_group)
                current_group = [op]
        
        if current_group:
            groups.append(current_group)
        
        return {"groups": groups, "priorities": priorities}
    
    def _low_level_schedule(self, high_level: Dict, odg: OperationDependencyGraph) -> Schedule:
        """低层调度: 改进列表调度"""
        schedule = Schedule()
        
        # 初始化资源
        self._init_resources()
        
        # 就绪列表
        ready_list = self._get_initial_ready_ops(odg)
        scheduled = set()
        current_time = 0
        
        while ready_list:
            # 按优先级排序
            ready_list.sort(key=lambda op: high_level["priorities"][op.id], reverse=True)
            
            # 尝试调度就绪操作
            scheduled_this_cycle = []
            for op in ready_list[:]:
                if self._can_schedule(op, current_time):
                    # 分配资源
                    resource = self._allocate_resource(op, current_time)
                    if resource:
                        end_time = current_time + self._get_duration(op)
                        schedule.operations.append((op.id, current_time, end_time))
                        
                        # 更新资源可用时间
                        resource.available_at = end_time
                        
                        scheduled.add(op.id)
                        scheduled_this_cycle.append(op)
                        ready_list.remove(op)
            
            # 更新就绪列表
            if scheduled_this_cycle:
                for op_id in scheduled:
                    successors = odg.get_successors(op_id)
                    for succ_id in successors:
                        if succ_id not in scheduled and self._is_ready(succ_id, scheduled, odg):
                            succ_op = odg.get_operation(succ_id)
                            if succ_op and succ_op not in ready_list:
                                ready_list.append(succ_op)
            
            # 推进时间
            if not scheduled_this_cycle:
                current_time += 1
            else:
                current_time = min(r.available_at for r in self.resources.values())
        
        # 计算调度长度
        schedule.length = max(end for _, _, end in schedule.operations) if schedule.operations else 0
        schedule.resource_utilization = len(schedule.operations) / (schedule.length * len(self.resources))
        
        return schedule
    
    def _calculate_priorities(self, odg: OperationDependencyGraph) -> Dict[str, float]:
        """计算操作优先级 (关键路径 + 浮动时间)"""
        # 计算关键路径长度
        cp_length = self._critical_path_length(odg)
        
        priorities = {}
        for op in odg.operations:
            # 优先级 = 关键路径贡献度 + 资源竞争程度
            cp_contrib = self._cp_contribution(op, odg)
            resource_competition = self._resource_competition(op, odg)
            
            priorities[op.id] = cp_contrib * 0.6 + resource_competition * 0.4
        
        return priorities
    
    def _critical_path_length(self, odg: OperationDependencyGraph) -> int:
        """计算关键路径长度"""
        # 动态规划计算最长路径
        memo = {}
        
        def longest_path(op_id: str) -> int:
            if op_id in memo:
                return memo[op_id]
            
            op = odg.get_operation(op_id)
            duration = self._get_duration(op) if op else 1
            
            successors = odg.get_successors(op_id)
            if not successors:
                memo[op_id] = duration
            else:
                memo[op_id] = duration + max(longest_path(s) for s in successors)
            
            return memo[op_id]
        
        # 找到最长路径
        max_length = 0
        for op in odg.operations:
            if not odg.get_predecessors(op.id):  # 起始节点
                max_length = max(max_length, longest_path(op.id))
        
        return max_length
    
    def _get_duration(self, op: Operation) -> int:
        """获取操作持续时间"""
        duration_map = {
            "create": 1,
            "move": 2,
            "split": 2,
            "merge": 2,
            "mix": 5,
            "heat": 10,
            "cool": 10,
            "hold": 5,
            "sense": 3,
            "image": 2
        }
        return duration_map.get(op.type, 1)
    
    def _can_parallel(self, op: Operation, group: List[Operation], odg: OperationDependencyGraph) -> bool:
        """检查操作是否可以与组内操作并行"""
        for g_op in group:
            # 检查依赖关系
            if odg.has_dependency(op.id, g_op.id) or odg.has_dependency(g_op.id, op.id):
                return False
            
            # 检查资源冲突
            if self._has_resource_conflict(op, g_op):
                return False
        
        return True
    
    def _has_resource_conflict(self, op1: Operation, op2: Operation) -> bool:
        """检查资源冲突"""
        # 简化: 相同类型的操作可能需要相同资源
        return op1.type == op2.type
    
    def _init_resources(self):
        """初始化资源"""
        # 加热器
        for i in range(4):
            self.resources[f"heater_{i}"] = Resource(
                id=f"heater_{i}",
                type="heater",
                location=(10 + i * 15, 30)
            )
        
        # 检测器
        for i in range(2):
            self.resources[f"detector_{i}"] = Resource(
                id=f"detector_{i}",
                type="detector",
                location=(20 + i * 20, 50)
            )
    
    def _can_schedule(self, op: Operation, current_time: int) -> bool:
        """检查操作是否可以在当前时间调度"""
        # 检查资源可用性
        available_resources = [r for r in self.resources.values() 
                              if r.type == op.type and r.available_at <= current_time]
        return len(available_resources) > 0
    
    def _allocate_resource(self, op: Operation, current_time: int) -> Optional[Resource]:
        """为操作分配资源"""
        available = [r for r in self.resources.values() 
                    if r.type == op.type and r.available_at <= current_time]
        return available[0] if available else None
    
    def _get_initial_ready_ops(self, odg: OperationDependencyGraph) -> List[Operation]:
        """获取初始就绪操作"""
        ready = []
        for op in odg.operations:
            if not odg.get_predecessors(op.id):
                ready.append(op)
        return ready
    
    def _is_ready(self, op_id: str, scheduled: Set[str], odg: OperationDependencyGraph) -> bool:
        """检查操作是否就绪"""
        predecessors = odg.get_predecessors(op_id)
        return all(p in scheduled for p in predecessors)
    
    def _path_planning(self, schedule: Schedule, odg: OperationDependencyGraph) -> Schedule:
        """路径规划"""
        # 为move操作规划路径
        # 使用A*算法
        # ...
        return schedule
```

#### 4.4.2 路径规划 (A*算法)

```python
# src/biocode/router.py
from typing import List, Tuple, Set, Dict
import heapq
from dataclasses import dataclass

@dataclass
class Node:
    """A*节点"""
    position: Tuple[int, int]
    g: float = 0  # 从起点到当前节点的代价
    h: float = 0  # 启发函数值
    parent: 'Node' = None
    
    @property
    def f(self) -> float:
        return self.g + self.h
    
    def __lt__(self, other):
        return self.f < other.f

class Router:
    """液滴路径规划器"""
    
    def __init__(self, width: int = 64, height: int = 64):
        self.width = width
        self.height = height
        self.obstacles: Set[Tuple[int, int]] = set()
        self.reserved: Dict[int, Set[Tuple[int, int]]] = {}  # 时间->占用位置
        
    def find_path(self, start: Tuple[int, int], goal: Tuple[int, int], 
                  start_time: int = 0) -> List[Tuple[int, int]]:
        """A*路径规划"""
        
        open_set = []
        closed_set: Set[Tuple[int, int]] = set()
        
        start_node = Node(start)
        start_node.h = self._heuristic(start, goal)
        heapq.heappush(open_set, start_node)
        
        while open_set:
            current = heapq.heappop(open_set)
            
            if current.position == goal:
                return self._reconstruct_path(current)
            
            closed_set.add(current.position)
            
            # 扩展邻居
            for neighbor_pos in self._get_neighbors(current.position):
                if neighbor_pos in closed_set:
                    continue
                
                if self._is_blocked(neighbor_pos, start_time + int(current.g) + 1):
                    continue
                
                neighbor = Node(neighbor_pos)
                neighbor.g = current.g + 1
                neighbor.h = self._heuristic(neighbor_pos, goal)
                neighbor.parent = current
                
                # 检查是否已在open_set中
                existing = next((n for n in open_set if n.position == neighbor_pos), None)
                if existing and existing.g <= neighbor.g:
                    continue
                
                heapq.heappush(open_set, neighbor)
        
        return []  # 未找到路径
    
    def _heuristic(self, pos: Tuple[int, int], goal: Tuple[int, int]) -> float:
        """曼哈顿距离启发函数"""
        return abs(pos[0] - goal[0]) + abs(pos[1] - goal[1])
    
    def _get_neighbors(self, pos: Tuple[int, int]) -> List[Tuple[int, int]]:
        """获取邻居位置 (4连通)"""
        directions = [(0, 1), (0, -1), (1, 0), (-1, 0)]
        neighbors = []
        
        for dx, dy in directions:
            nx, ny = pos[0] + dx, pos[1] + dy
            if 0 <= nx < self.width and 0 <= ny < self.height:
                neighbors.append((nx, ny))
        
        return neighbors
    
    def _is_blocked(self, pos: Tuple[int, int], time: int) -> bool:
        """检查位置在指定时间是否被占用"""
        if pos in self.obstacles:
            return True
        
        if time in self.reserved and pos in self.reserved[time]:
            return True
        
        return False
    
    def _reconstruct_path(self, node: Node) -> List[Tuple[int, int]]:
        """重建路径"""
        path = []
        current = node
        
        while current:
            path.append(current.position)
            current = current.parent
        
        return path[::-1]
    
    def reserve_path(self, path: List[Tuple[int, int]], start_time: int):
        """预留路径"""
        for i, pos in enumerate(path):
            time = start_time + i
            if time not in self.reserved:
                self.reserved[time] = set()
            self.reserved[time].add(pos)
    
    def add_obstacle(self, pos: Tuple[int, int]):
        """添加障碍物"""
        self.obstacles.add(pos)
    
    def clear_reservations(self):
        """清除预留"""
        self.reserved.clear()
```

### 4.5 Biocode编译器

```python
# src/biocode/compiler.py
from typing import List, Dict, Tuple
from .parser import ASTNode
from ..models.odg import OperationDependencyGraph

class BiocodeCompiler:
    """Biocode编译器"""
    
    def __init__(self):
        self.symbol_table: Dict[str, Dict] = {}
        self.chip_config: Dict = {}
        
    def compile(self, ast: ASTNode) -> Dict:
        """编译Biocode AST"""
        
        # 1. 语义分析
        self._semantic_analysis(ast)
        
        # 2. 构建ODG
        odg = self._build_odg(ast)
        
        # 3. 调度
        from .scheduler import Scheduler
        scheduler = Scheduler(
            self.chip_config.get("width", 64),
            self.chip_config.get("height", 64)
        )
        schedule = scheduler.schedule(odg)
        
        # 4. 生成电极控制序列
        electrode_sequence = self._generate_electrode_sequence(schedule, odg)
        
        return {
            "odg": odg,
            "schedule": schedule,
            "electrode_sequence": electrode_sequence,
            "symbol_table": self.symbol_table
        }
    
    def _semantic_analysis(self, ast: ASTNode):
        """语义分析"""
        
        def analyze_node(node: ASTNode):
            node_type = node.get("type")
            
            if node_type == "chip_decl":
                # 芯片声明
                self.chip_config = {
                    "name": node.get("name"),
                    "width": node.get("width"),
                    "height": node.get("height")
                }
            
            elif node_type == "variable_decl":
                # 变量声明
                var_name = node.get("name")
                var_type = node.get("var_type")
                
                if var_name in self.symbol_table:
                    raise SemanticError(f"变量 '{var_name}' 重复声明")
                
                self.symbol_table[var_name] = {
                    "type": var_type,
                    "declared_at": node.get("line", 0)
                }
            
            elif node_type == "variable_ref":
                # 变量引用
                var_name = node.get("name")
                if var_name not in self.symbol_table:
                    raise SemanticError(f"变量 '{var_name}' 未声明")
            
            # 递归分析子节点
            for child in node.get("children", []):
                analyze_node(child)
        
        analyze_node(ast)
    
    def _build_odg(self, ast: ASTNode) -> OperationDependencyGraph:
        """从AST构建操作依赖图"""
        odg = OperationDependencyGraph()
        
        def traverse(node: ASTNode, parent_op: str = None):
            node_type = node.get("type")
            
            if node_type in ["create", "move", "split", "merge", "mix", 
                           "heat", "cool", "hold", "sense", "image"]:
                # 创建操作节点
                op = Operation(
                    id=f"op_{len(odg.operations)}",
                    type=node_type,
                    params=node.get("params", {}),
                    line=node.get("line", 0)
                )
                odg.add_operation(op)
                
                # 添加依赖边
                if parent_op:
                    odg.add_dependency(parent_op, op.id)
                
                return op.id
            
            elif node_type == "seq_block":
                # 顺序块: 子操作依次依赖
                last_op = parent_op
                for child in node.get("children", []):
                    op_id = traverse(child, last_op)
                    if op_id:
                        last_op = op_id
            
            elif node_type == "par_block":
                # 并行块: 子操作都依赖父操作
                for child in node.get("children", []):
                    traverse(child, parent_op)
            
            elif node_type == "loop":
                # 循环: 展开或保持循环结构
                count = node.get("count", 1)
                for i in range(count):
                    for child in node.get("children", []):
                        traverse(child, parent_op)
            
            return None
        
        traverse(ast)
        return odg
    
    def _generate_electrode_sequence(self, schedule, odg) -> List[Dict]:
        """生成电极控制序列"""
        sequence = []
        
        for op_id, start_time, end_time in schedule.operations:
            op = odg.get_operation(op_id)
            if not op:
                continue
            
            # 根据操作类型生成电极控制
            if op.type == "move":
                # 移动操作: 生成电极激活序列
                control = {
                    "time": start_time,
                    "operation": "move",
                    "electrodes": self._get_move_electrodes(op),
                    "duration": end_time - start_time
                }
                sequence.append(control)
            
            elif op.type == "heat":
                control = {
                    "time": start_time,
                    "operation": "heat",
                    "electrodes": self._get_heat_electrodes(op),
                    "temperature": op.params.get("temperature", 25),
                    "duration": end_time - start_time
                }
                sequence.append(control)
            
            # ... 其他操作类型
        
        # 按时间排序
        sequence.sort(key=lambda x: x["time"])
        
        return sequence
    
    def _get_move_electrodes(self, op) -> List[Tuple[int, int]]:
        """获取移动操作的电极序列"""
        # 简化的电极选择
        from_pos = op.params.get("from")
        to_pos = op.params.get("to")
        
        if from_pos and to_pos:
            # 直线路径
            electrodes = []
            x1, y1 = from_pos
            x2, y2 = to_pos
            
            # Bresenham直线算法
            dx = abs(x2 - x1)
            dy = abs(y2 - y1)
            sx = 1 if x1 < x2 else -1
            sy = 1 if y1 < y2 else -1
            err = dx - dy
            
            x, y = x1, y1
            while True:
                electrodes.append((x, y))
                if x == x2 and y == y2:
                    break
                e2 = 2 * err
                if e2 > -dy:
                    err -= dy
                    x += sx
                if e2 < dx:
                    err += dx
                    y += sy
            
            return electrodes
        
        return []
    
    def _get_heat_electrodes(self, op) -> List[Tuple[int, int]]:
        """获取加热操作的电极"""
        location = op.params.get("location")
        if location:
            # 加热区域 (3x3)
            x, y = location
            electrodes = []
            for dx in range(-1, 2):
                for dy in range(-1, 2):
                    electrodes.append((x + dx, y + dy))
            return electrodes
        return []

class SemanticError(Exception):
    """语义错误"""
    pass
```

---

## 5. 部署与测试

### 5.1 主程序入口

```python
# src/main.py
import os
import sys
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn

# 加载环境变量
load_dotenv()

# 添加src到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agents.requirement_agent import RequirementAgent
from agents.retrieval_agent import RetrievalAgent
from agents.codegen_agent import CodeGenAgent
from agents.verification_agent import VerificationAgent
from agents.base_agent import AgentContext

console = Console()

class RMABFramework:
    """RMAB框架主类"""
    
    def __init__(self):
        self.requirement_agent = RequirementAgent()
        self.retrieval_agent = RetrievalAgent()
        self.codegen_agent = CodeGenAgent()
        self.verification_agent = VerificationAgent()
        
    def generate(self, query: str, max_iterations: int = 3) -> Dict:
        """
        端到端代码生成
        
        Args:
            query: 自然语言描述
            max_iterations: 最大迭代次数
            
        Returns:
            生成结果
        """
        console.print(Panel.fit(f"[bold blue]输入: {query}[/bold blue]"))
        
        context = AgentContext(
            query=query,
            max_iterations=max_iterations
        )
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            
            # 迭代生成
            for iteration in range(max_iterations):
                context.iteration = iteration
                
                task = progress.add_task(
                    description=f"[cyan]迭代 {iteration + 1}/{max_iterations}...", 
                    total=None
                )
                
                # 1. 需求解析
                progress.update(task, description="[cyan]需求解析...")
                context = self.requirement_agent.execute(context)
                
                # 2. 知识检索
                progress.update(task, description="[cyan]知识检索...")
                context = self.retrieval_agent.execute(context)
                
                # 3. 代码生成
                progress.update(task, description="[cyan]代码生成...")
                context = self.codegen_agent.execute(context)
                
                # 4. 验证
                progress.update(task, description="[cyan]验证优化...")
                context = self.verification_agent.execute(context)
                
                progress.remove_task(task)
                
                # 检查结果
                if context.verification_result and context.verification_result.get("passed"):
                    console.print("[bold green]✓ 验证通过![/bold green]")
                    break
                else:
                    errors = context.verification_result.get("errors", [])
                    console.print(f"[yellow]⚠ 发现 {len(errors)} 个错误，准备修正...[/yellow]")
                    
                    if iteration == max_iterations - 1:
                        console.print("[red]✗ 达到最大迭代次数，生成失败[/red]")
        
        return {
            "query": query,
            "biocode": context.biocode,
            "verification": context.verification_result,
            "iterations": context.iteration + 1,
            "success": context.verification_result.get("passed", False) if context.verification_result else False
        }

def main():
    """主函数"""
    console.print(Panel.fit(
        "[bold green]RMAB框架 - DMFB自然语言编程系统[/bold green]\n"
        "基于RAG与多Agent协同的生物芯片代码生成",
        title="欢迎使用"
    ))
    
    framework = RMABFramework()
    
    # 示例查询
    examples = [
        "执行30个PCR循环，每个循环包括95°C变性30秒、55°C退火30秒、72°C延伸45秒",
        "将样品液滴从(10,10)移动到(30,30)，然后加热到60°C保持5分钟",
        "创建两个液滴，混合后在37°C孵育10分钟，然后进行荧光检测"
    ]
    
    console.print("\n[bold]示例查询:[/bold]")
    for i, example in enumerate(examples, 1):
        console.print(f"{i}. {example}")
    
    console.print("\n" + "="*60)
    
    # 运行示例
    for query in examples:
        result = framework.generate(query)
        
        console.print("\n" + "="*60)
        console.print("[bold]生成的Biocode:[/bold]")
        console.print(Panel(result["biocode"], title="Biocode", border_style="green"))
        
        console.print(f"\n[bold]统计:[/bold]")
        console.print(f"- 迭代次数: {result['iterations']}")
        console.print(f"- 验证通过: {'✓' if result['success'] else '✗'}")
        
        if result['verification']:
            metrics = result['verification'].get('metrics', {})
            if metrics:
                console.print(f"- 调度长度: {metrics.get('schedule_length', 'N/A')}")
                console.print(f"- 资源利用率: {metrics.get('resource_utilization', 'N/A'):.2%}" if metrics.get('resource_utilization') else "- 资源利用率: N/A")
        
        console.print("\n" + "="*60)

if __name__ == "__main__":
    main()
```

### 5.2 FastAPI服务

```python
# src/api.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
import uvicorn
from main import RMABFramework

app = FastAPI(
    title="RMAB API",
    description="DMFB生物芯片自然语言编程接口",
    version="1.0.0"
)

# 初始化框架
framework = RMABFramework()

class GenerateRequest(BaseModel):
    """生成请求"""
    query: str
    max_iterations: Optional[int] = 3

class GenerateResponse(BaseModel):
    """生成响应"""
    success: bool
    query: str
    biocode: Optional[str]
    verification: Optional[Dict[str, Any]]
    iterations: int
    message: str

@app.post("/generate", response_model=GenerateResponse)
async def generate(request: GenerateRequest):
    """
    生成Biocode
    
    - **query**: 自然语言描述
    - **max_iterations**: 最大迭代次数 (默认3)
    """
    try:
        result = framework.generate(request.query, request.max_iterations)
        
        return GenerateResponse(
            success=result["success"],
            query=result["query"],
            biocode=result["biocode"],
            verification=result["verification"],
            iterations=result["iterations"],
            message="生成成功" if result["success"] else "生成失败，请检查输入"
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy", "service": "RMAB API"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

### 5.3 部署脚本

```bash
#!/bin/bash
# scripts/setup.sh

echo "=== RMAB框架安装脚本 ==="

# 创建虚拟环境
echo "创建虚拟环境..."
python3 -m venv venv
source venv/bin/activate

# 安装依赖
echo "安装依赖..."
pip install -r requirements.txt

# 下载嵌入模型
echo "下载嵌入模型..."
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-large-zh-v1.5')"

# 创建目录
echo "创建项目目录..."
mkdir -p knowledge_base/primitives
mkdir -p knowledge_base/examples
mkdir -p knowledge_base/constraints
mkdir -p chroma_db
mkdir -p logs

# 设置环境变量
echo "设置环境变量..."
if [ ! -f .env ]; then
    cat > .env << EOF
OPENAI_API_KEY=your_api_key_here
MODEL_NAME=gpt-4
EMBEDDING_MODEL=BAAI/bge-large-zh-v1.5
CHROMA_DB_PATH=./chroma_db
LOG_LEVEL=INFO
EOF
    echo "请编辑 .env 文件，设置你的API密钥"
fi

echo "=== 安装完成 ==="
echo "使用方法:"
echo "1. 编辑 .env 文件设置API密钥"
echo "2. 运行: python src/main.py"
echo "3. 或启动API服务: python src/api.py"
```

### 5.4 测试脚本

```python
# tests/test_end_to_end.py
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from main import RMABFramework

class TestEndToEnd:
    """端到端测试"""
    
    @pytest.fixture
    def framework(self):
        return RMABFramework()
    
    def test_pcr_protocol(self, framework):
        """测试PCR协议生成"""
        query = "执行30个PCR循环，每个循环包括95°C变性30秒、55°C退火30秒、72°C延伸45秒"
        
        result = framework.generate(query, max_iterations=3)
        
        assert result["success"] is True
        assert result["biocode"] is not None
        assert "repeat" in result["biocode"].lower() or "循环" in result["biocode"]
        assert "95" in result["biocode"]
        assert "55" in result["biocode"]
        assert "72" in result["biocode"]
    
    def test_simple_move(self, framework):
        """测试简单移动操作"""
        query = "将液滴从(10,10)移动到(30,30)"
        
        result = framework.generate(query, max_iterations=2)
        
        assert result["success"] is True
        assert "move" in result["biocode"].lower()
    
    def test_mix_and_detect(self, framework):
        """测试混合和检测"""
        query = "混合两个液滴5秒，然后进行荧光检测"
        
        result = framework.generate(query, max_iterations=2)
        
        assert result["success"] is True
        assert "mix" in result["biocode"].lower() or "merge" in result["biocode"].lower()
        assert "sense" in result["biocode"].lower() or "detect" in result["biocode"].lower()

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
```

---

## 6. 完整代码示例

### 6.1 知识库构建脚本

```python
# scripts/build_knowledge_base.py
"""
构建Biocode知识库
"""
import json
import os
from src.rag.embedder import Embedder
from src.rag.vector_store import VectorStore

def build_primitives_kb():
    """构建原语知识库"""
    
    primitives = [
        {
            "id": "prim_create",
            "type": "primitive",
            "name": "create",
            "content": """
操作: create(location)
功能: 在指定位置创建液滴
参数:
  - location: 位置坐标 (x, y)
示例:
  droplet d1 = create((10, 10))
注意事项:
  - 位置必须在芯片范围内
  - 该位置不能已被占用
""",
            "syntax": "create((x, y))",
            "description": "在指定电极位置创建液滴"
        },
        {
            "id": "prim_move",
            "type": "primitive",
            "name": "move",
            "content": """
操作: move(droplet, location)
功能: 移动液滴到指定位置
参数:
  - droplet: 液滴变量
  - location: 目标位置 (x, y)
示例:
  move(d1, (30, 30))
注意事项:
  - 路径必须畅通
  - 避免与其他液滴碰撞
""",
            "syntax": "move(droplet, (x, y))",
            "description": "移动液滴到目标位置"
        },
        {
            "id": "prim_merge",
            "type": "primitive",
            "name": "merge",
            "content": """
操作: merge(d1, d2, location)
功能: 合并两个液滴
参数:
  - d1: 第一个液滴
  - d2: 第二个液滴
  - location: 合并位置
示例:
  droplet mixed = merge(d1, d2, (20, 20))
注意事项:
  - 两个液滴必须相邻
  - 合并后体积相加
""",
            "syntax": "merge(d1, d2, location)",
            "description": "合并两个液滴"
        },
        {
            "id": "prim_heat",
            "type": "primitive",
            "name": "heat",
            "content": """
操作: heat(droplet, temperature, duration)
功能: 加热液滴到指定温度
参数:
  - droplet: 液滴变量
  - temperature: 目标温度 (°C)
  - duration: 持续时间 (秒)
示例:
  heat(d1, 95°C, 30s)
注意事项:
  - 需要加热器模块
  - 温度范围: 4°C - 100°C
""",
            "syntax": "heat(droplet, temp, duration)",
            "description": "加热液滴"
        },
        {
            "id": "prim_loop",
            "type": "primitive",
            "name": "repeat",
            "content": """
操作: repeat(n) { ... }
功能: 重复执行代码块n次
参数:
  - n: 重复次数
示例:
  repeat(30) {
      heat(d1, 95°C, 30s)
      cool(d1, 55°C, 30s)
  }
注意事项:
  - n必须是正整数
  - 循环体内可以嵌套其他结构
""",
            "syntax": "repeat(n) { ... }",
            "description": "循环控制"
        }
    ]
    
    return primitives

def build_examples_kb():
    """构建示例知识库"""
    
    examples = [
        {
            "id": "ex_pcr",
            "type": "example",
            "name": "PCR扩增",
            "content": """
PCR扩增协议示例
""",
            "code": """chip dmfb {
    size = (64, 64)
}

region sample_zone = (10, 10):(20, 20)
region pcr_zone = (25, 30):(35, 40)

droplet sample = create(sample_zone.center)
move(sample, pcr_zone.center)

repeat(30) {
    par {
        heat(sample, 95°C, 30s)  // 变性
    }
    par {
        cool(sample, 55°C, 30s)  // 退火
    }
    par {
        heat(sample, 72°C, 45s)  // 延伸
    }
}

sense(sample, fluorescence)
"""
        },
        {
            "id": "ex_elisa",
            "type": "example",
            "name": "ELISA检测",
            "content": """
ELISA检测协议示例
""",
            "code": """chip dmfb {
    size = (64, 64)
}

// 样品准备
droplet sample = create((10, 10))
droplet reagent = create((10, 20))

// 混合
move(sample, (30, 15))
move(reagent, (30, 15))
droplet mixture = merge(sample, reagent, (30, 15))

// 孵育
heat(mixture, 37°C, 30min)

// 洗涤
repeat(3) {
    droplet wash = create((40, 15))
    droplet mixture = merge(mixture, wash, (35, 15))
    move(mixture, (30, 15))
}

// 检测
sense(mixture, absorbance)
"""
        }
    ]
    
    return examples

def main():
    """主函数"""
    print("=== 构建Biocode知识库 ===")
    
    # 1. 收集文档
    print("收集文档...")
    documents = []
    documents.extend(build_primitives_kb())
    documents.extend(build_examples_kb())
    
    print(f"共 {len(documents)} 个文档")
    
    # 2. 初始化嵌入模型
    print("初始化嵌入模型...")
    embedder = Embedder()
    
    # 3. 生成嵌入
    print("生成嵌入向量...")
    for doc in documents:
        doc["embedding"] = embedder.encode(doc["content"])
    
    # 4. 存储到向量数据库
    print("存储到向量数据库...")
    vector_store = VectorStore()
    vector_store.add_documents(documents)
    vector_store.persist()
    
    print("=== 知识库构建完成 ===")
    print(f"存储路径: ./chroma_db")

if __name__ == "__main__":
    main()
```

### 6.2 配置文件

```yaml
# config/config.yaml
# RMAB框架主配置

# LLM配置
llm:
  model: "gpt-4"  # 或 "qwen2.5-72b", "deepseek-chat"
  temperature: 0.2
  max_tokens: 4096
  api_key: ${OPENAI_API_KEY}

# 嵌入模型配置
embedding:
  model: "BAAI/bge-large-zh-v1.5"
  dimension: 1024

# RAG配置
rag:
  vector_store:
    type: "chroma"
    persist_dir: "./chroma_db"
  
  retrieval:
    top_k: 5
    dense_weight: 0.5
    sparse_weight: 0.3
    rank_bonus: 0.2

# Agent配置
agents:
  requirement:
    model: "gpt-4"
    temperature: 0.1
  
  retrieval:
    model: "gpt-4"
  
  codegen:
    model: "gpt-4"
    temperature: 0.2
  
  verification:
    model: "gpt-4"
    temperature: 0.0

# 调度配置
scheduler:
  chip_width: 64
  chip_height: 64
  heater_count: 4
  detector_count: 2

# 编译配置
compiler:
  output_format: "electrode_sequence"
  enable_optimization: true

# 日志配置
logging:
  level: "INFO"
  file: "./logs/rmab.log"
```

---

## 7. 性能优化建议

### 7.1 缓存策略

```python
# 实现LLM响应缓存
from functools import lru_cache
import hashlib

class LLMCache:
    """LLM响应缓存"""
    
    def __init__(self, max_size: int = 1000):
        self.cache = {}
        self.max_size = max_size
    
    def _get_key(self, prompt: str) -> str:
        return hashlib.md5(prompt.encode()).hexdigest()
    
    def get(self, prompt: str) -> Optional[str]:
        key = self._get_key(prompt)
        return self.cache.get(key)
    
    def set(self, prompt: str, response: str):
        key = self._get_key(prompt)
        if len(self.cache) >= self.max_size:
            # LRU淘汰
            oldest_key = next(iter(self.cache))
            del self.cache[oldest_key]
        self.cache[key] = response
```

### 7.2 并行处理

```python
# 并行Agent执行
import asyncio
from concurrent.futures import ThreadPoolExecutor

class ParallelRMAB(RMABFramework):
    """并行版本RMAB"""
    
    def __init__(self):
        super().__init__()
        self.executor = ThreadPoolExecutor(max_workers=4)
    
    async def generate_parallel(self, query: str) -> Dict:
        """并行生成"""
        context = AgentContext(query=query)
        
        # 并行执行需求解析和知识检索
        tasks = [
            asyncio.create_task(self._run_agent(self.requirement_agent, context)),
            asyncio.create_task(self._warmup_retrieval(query))
        ]
        
        await asyncio.gather(*tasks)
        
        # 后续串行执行
        context = self.retrieval_agent.execute(context)
        context = self.codegen_agent.execute(context)
        context = self.verification_agent.execute(context)
        
        return {
            "biocode": context.biocode,
            "success": context.verification_result.get("passed", False)
        }
```

---

## 8. 总结

本实现指南提供了RMAB框架的完整实现方案，包括:

1. **Biocode DSL设计**: 定义了完整的语法体系和编译语义
2. **四Agent协同架构**: 实现了需求解析、知识检索、代码生成、验证优化的完整流程
3. **RAG检索增强**: 混合检索策略提升知识获取质量
4. **分层调度优化**: 高层调度草图 + 低层列表调度 + A*路径规划
5. **完整部署方案**: 从代码到服务的完整实现

### 下一步行动

1. **克隆代码库**并安装依赖
2. **配置API密钥** (OpenAI或其他LLM服务)
3. **构建知识库**运行 `python scripts/build_knowledge_base.py`
4. **运行测试**验证系统功能
5. **部署API服务**提供在线服务

### 扩展方向

- 集成更多LLM模型 (本地部署、开源模型)
- 支持连续流微流体芯片 (CFMB)
- 添加可视化调试工具
- 实现数字孪生仿真

---

**参考论文**: 基于RAG与多Agent协同的DMFB生物芯片自然语言编程方法研究
