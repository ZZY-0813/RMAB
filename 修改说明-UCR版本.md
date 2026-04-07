# RMAB框架修改说明 - UCR DAG版本

## 概述

根据UCR (UC Riverside) 框架提供的39个协议数据，我将整个RMAB框架从输出论文中的Biocode格式，改为输出**UCR DAG格式**。

---

## 核心修改

### 1. 数据模型 (`src/models/`)

#### 新增文件: `ucr_dag.py`

完全重写了数据模型，使用UCR DAG格式：

```python
@dataclass
class UCRNode:
    id: int
    type: UCRNodeType      # DISPENSE, MIX, DILUTE, SPLIT, DETECT, OUTPUT
    param1: str            # 试剂名/参数1
    param2: str            # 体积/参数2
    name: str              # 节点名称

@dataclass
class UCREdge:
    source: int
    target: int

@dataclass
class UCRDAG:
    name: str
    nodes: List[UCRNode]
    edges: List[UCREdge]
```

**主要方法:**
- `to_dag_text()`: 转换为UCR DAG文本格式
- `from_dag_text()`: 从UCR DAG文本解析
- `validate()`: 验证DAG有效性
- `topological_sort()`: 拓扑排序

---

### 2. 需求解析Agent (`src/agents/requirement_agent_ucr.py`)

**修改前:** 输出论文中的Biocode格式
```biocode
chip dmfb {
    size = (64, 64)
}
droplet d1 = create((10, 10))
```

**修改后:** 输出UCR DAG格式
```
DAGNAME (ProtocolName)
NODE (1, DISPENSE, Plasma, 10, DIS1)
EDGE (1, 3)
```

**主要功能:**
- 使用LLM直接生成UCR DAG
- 基于规则的回退方案
- 提取试剂名称和操作类型

---

### 3. 代码生成Agent (`src/agents/codegen_agent_ucr.py`)

**修改前:** 生成Biocode DSL

**修改后:** 生成UCR DAG

**提示模板更新:**
```
## UCR DAG格式规范

DAGNAME (ProtocolName)
NODE (id, TYPE, param1, param2, name)
EDGE (source, target)

## 操作类型
1. DISPENSE - 分配试剂
   NODE (id, DISPENSE, reagent_name, volume, node_name)
   
2. MIX - 混合两个液滴
   NODE (id, MIX, param1, param2, name)
   
3. OUTPUT - 输出结果 (只有4个参数)
   NODE (id, OUTPUT, output, name)
```

---

### 4. 验证Agent (`src/agents/verification_agent_ucr.py`)

**修改前:** 验证Biocode语法、语义、调度

**修改后:** 验证UCR DAG

**验证内容:**
1. **解析检查**: 是否能正确解析DAG文本
2. **结构验证**:
   - 节点ID唯一性
   - 边引用的节点是否存在
   - 是否有环
   - 是否有孤立节点
3. **语义验证**:
   - DISPENSE节点应该是根节点（没有入边）
   - OUTPUT节点应该是叶子节点（没有出边）
   - MIX/DILUTE节点应该有2个输入
   - SPLIT节点应该有1个输入和2个输出

---

### 5. 知识检索Agent (`src/agents/retrieval_agent_ucr.py`)

**修改前:** 从手动构建的知识库检索Biocode原语和示例

**修改后:** 从39个UCR协议中检索相关协议

**检索逻辑:**
```python
def _calculate_relevance(self, protocol, query, keywords):
    score = 0.0
    name = protocol.get("name", "").lower()
    
    # 名称匹配
    for keyword in keywords:
        if keyword.lower() in name:
            score += 2.0
    
    # 协议类型匹配
    if "pcr" in name and "pcr" in query_lower:
        score += 1.5
    if "protein" in name and "protein" in query:
        score += 1.5
    
    return score
```

---

### 6. 主程序 (`src/main_ucr.py`)

**修改前:** `main.py` - 输出Biocode

**修改后:** `main_ucr.py` - 输出UCR DAG

**示例输出:**
```
生成的UCR DAG:
// DAG Specification for MixDetect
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

---

## UCR知识库

### 数据来源

从UCR Microfluidics Lab GitHub下载:
- https://github.com/UCRMicrofluidics/MFSimStatic

### 协议列表 (39个)

| 类别 | 协议 |
|------|------|
| **PCR** | PCR, PCRDilute |
| **体外诊断** | InVitro_Ex1_2s_2r ~ InVitro_Ex5_4s_4r (5个) |
| **蛋白质分析** | Protein, ProteinDilute, ProteinSplit系列 (20+) |
| **基准测试** | CoDos5React2, Gorma23, Remia系列, griffith |

### 文件位置

```
knowledge_base/ucr/
├── ucr_original/          # 39个原始UCR协议文件 (.txt)
├── ucr_protocols_index.json  # 协议索引
├── all_protocols.txt      # 所有协议合并视图
└── README.md              # 格式说明
```

---

## UCR DAG格式规范

### 完整格式

```
// DAG Specification for ProtocolName
DAGNAME (ProtocolName)
NODE (1, DISPENSE, reagent1, volume1, DIS1)
EDGE (1, 3)
NODE (2, DISPENSE, reagent2, volume2, DIS2)
EDGE (2, 3)
NODE (3, MIX, 2, 5, MIX1)
EDGE (3, 4)
NODE (4, OUTPUT, output, OUT1)
```

### 操作类型详解

| 类型 | 参数 | 示例 |
|------|------|------|
| **DISPENSE** | (id, DISPENSE, reagent, volume, name) | `NODE (1, DISPENSE, Plasma, 10, DIS1)` |
| **MIX** | (id, MIX, param1, param2, name) | `NODE (3, MIX, 2, 5, MIX1)` |
| **DILUTE** | (id, DILUTE, param1, param2, name) | `NODE (4, DILUTE, 2, 2, Dilute)` |
| **SPLIT** | (id, SPLIT, param1, param2, name) | `NODE (5, SPLIT, 2, 2, Split)` |
| **DETECT** | (id, DETECT, param1, param2, name) | `NODE (6, DETECT, 1, 5, DET1)` |
| **OUTPUT** | (id, OUTPUT, output, name) | `NODE (7, OUTPUT, output, OUT1)` |

### 规则

1. **节点ID**: 从1开始递增
2. **DISPENSE**: 是输入节点（没有入边）
3. **OUTPUT**: 是输出节点（没有出边）
4. **EDGE**: 定义依赖关系 `source -> target`
5. **顺序**: 每个NODE后面跟着它的出边EDGE

---

## 使用方法

### 1. 安装依赖

```bash
cd rmab-framework
pip install -r requirements.txt
```

### 2. 配置API密钥

```bash
cp .env.example .env
# 编辑 .env 文件，设置 OPENAI_API_KEY
```

### 3. 运行程序

```bash
python3 src/main_ucr.py
```

### 4. 示例交互

```
RMAB框架 - UCR DAG版本
========================================
示例查询:
1. 混合Plasma和Glucose，然后检测
2. 执行PCR扩增：混合tris-hcl、kcl、bovine和gelatin
3. 稀释样品两次，然后输出
4. 分裂液滴为两份，分别与不同试剂混合

选择: 1

--- 迭代 1/3 ---
✓ DAG: 5 节点, 4 边
✓ 检索到 3 个相关UCR协议
✓ 生成 10 行DAG
✓ 验证通过!

生成的UCR DAG:
// DAG Specification for MixDetect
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

---

## 与UCR仿真器集成

生成的UCR DAG可直接用于UCR MFSimStatic仿真器：

```bash
# 保存生成的DAG
echo "生成的DAG内容" > my_protocol.txt

# 放入UCR仿真器Assays目录
cp my_protocol.txt /path/to/MFSimStatic/Assays/

# 运行仿真
# (需要UCR MFSimStatic框架)
```

---

## 文件变更列表

### 新增文件

| 文件 | 说明 |
|------|------|
| `src/models/ucr_dag.py` | UCR DAG数据模型 |
| `src/agents/requirement_agent_ucr.py` | UCR版本需求解析Agent |
| `src/agents/retrieval_agent_ucr.py` | UCR版本知识检索Agent |
| `src/agents/codegen_agent_ucr.py` | UCR版本代码生成Agent |
| `src/agents/verification_agent_ucr.py` | UCR版本验证Agent |
| `src/main_ucr.py` | UCR版本主程序 |
| `knowledge_base/ucr/` | UCR协议知识库 (39个协议) |

### 修改文件

| 文件 | 修改内容 |
|------|----------|
| `src/agents/__init__.py` | 导出UCR版本Agent |
| `src/models/__init__.py` | 导出UCR DAG模型 |
| `README.md` | 更新为UCR DAG版本说明 |

---

## 总结

### 修改前 (论文Biocode格式)

```biocode
chip dmfb {
    size = (64, 64)
}
region sample_zone = (10, 10):(20, 20)
droplet sample = create(sample_zone.center)
move(sample, (30, 30))
heat(sample, 95°C, 30s)
```

### 修改后 (UCR DAG格式)

```
DAGNAME (ProtocolName)
NODE (1, DISPENSE, reagent, 10, DIS1)
EDGE (1, 2)
NODE (2, MIX, 2, 5, MIX1)
EDGE (2, 3)
NODE (3, OUTPUT, output, OUT1)
```

### 优势

1. **权威性**: UCR格式是DMFB领域最权威的协议描述格式
2. **兼容性**: 可直接用于UCR仿真器
3. **简洁性**: DAG格式更简洁，便于解析和处理
4. **标准化**: 与39个UCR基准测试协议格式一致

---

## 参考

- UCR Microfluidics Lab: https://github.com/UCRMicrofluidics/MFSimStatic
- 论文: "基于RAG与多Agent协同的DMFB生物芯片自然语言编程方法研究"
