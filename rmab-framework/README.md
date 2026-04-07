# RMAB Framework (UCR DAG Version)

**RAG-Multi-Agent-UCRDAG Framework**

基于RAG与多Agent协同的DMFB自然语言编程框架 - **UCR DAG版本**

---

## 项目简介

RMAB框架实现了从自然语言描述到**UCR DAG格式**的端到端转换。

### 输出格式

本框架输出 **UCR (UC Riverside) DAG格式**，这是DMFB领域最权威的协议描述格式：

```
DAGNAME (ProtocolName)
NODE (id, TYPE, param1, param2, name)
EDGE (source, target)
```

### 核心特性

- **UCR DAG输出**: 与UCR框架兼容的DAG格式
- **四Agent协同**: 需求解析、知识检索、代码生成、验证优化
- **RAG增强**: 从39个UCR协议中检索相关知识
- **直接可用**: 生成的DAG可直接用于UCR仿真器

---

## 快速开始

### 环境要求

- Python 3.10+
- OpenAI API Key (或其他LLM服务)

### 安装步骤

1. **解压并进入目录**
```bash
tar -xzf rmab-framework-final.tar.gz
cd rmab-framework
```

2. **运行安装脚本**
```bash
chmod +x scripts/setup.sh
./scripts/setup.sh
```

3. **配置环境变量**
```bash
cp .env.example .env
# 编辑 .env 文件，设置你的API密钥
```

### 使用方法

#### 交互式演示

```bash
python3 src/main_ucr.py
```

#### 示例输出

**输入:**
```
混合Plasma和Glucose，然后检测
```

**输出UCR DAG:**
```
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

## UCR DAG格式规范

### 操作类型

| 类型 | 格式 | 说明 |
|------|------|------|
| **DISPENSE** | `NODE (id, DISPENSE, reagent, volume, name)` | 分配试剂 |
| **MIX** | `NODE (id, MIX, param1, param2, name)` | 混合液滴 |
| **DILUTE** | `NODE (id, DILUTE, param1, param2, name)` | 稀释液滴 |
| **SPLIT** | `NODE (id, SPLIT, param1, param2, name)` | 分裂液滴 |
| **DETECT** | `NODE (id, DETECT, param1, param2, name)` | 检测分析 |
| **OUTPUT** | `NODE (id, OUTPUT, output, name)` | 输出结果 |

### 完整示例

```
// DAG Specification for B1_PCR_Mix
DAGNAME (B1_PCR_Mix)
NODE (1, DISPENSE, tris-hcl, 10, DIS1)
EDGE (1, 3)
NODE (2, DISPENSE, kcl, 10, DIS2)
EDGE (2, 3)
NODE (3, MIX, 2, 3, MIX1)
EDGE (3, 13)
NODE (4, DISPENSE, bovine, 10, DIS3)
EDGE (4, 6)
NODE (5, DISPENSE, gelatin, 10, DIS4)
EDGE (5, 6)
NODE (6, MIX, 2, 3, MIX2)
EDGE (6, 13)
...
NODE (16, OUTPUT, output, OUT1)
```

---

## 项目结构

```
rmab-framework/
├── src/                          # 源代码
│   ├── agents/                   # 四Agent实现 (UCR版本)
│   │   ├── base_agent.py
│   │   ├── requirement_agent_ucr.py   # 需求解析 -> UCR DAG
│   │   ├── retrieval_agent_ucr.py     # 知识检索 -> UCR协议
│   │   ├── codegen_agent_ucr.py       # 代码生成 -> UCR DAG
│   │   └── verification_agent_ucr.py  # 验证 -> UCR DAG
│   ├── models/                   # 数据模型
│   │   └── ucr_dag.py            # UCR DAG模型
│   ├── main_ucr.py               # 主程序 (UCR版本)
│   └── api.py                    # API服务
├── knowledge_base/               # 知识库
│   └── ucr/                      # UCR协议库
│       ├── ucr_original/         # 39个原始UCR协议
│       ├── ucr_protocols_index.json
│       └── README.md
├── scripts/                      # 脚本
├── requirements.txt              # 依赖
├── .env.example                  # 环境变量示例
└── README.md                     # 本文件
```

---

## 系统架构

```
用户输入 (自然语言)
    ↓
┌─────────────────────────────────────┐
│  需求解析Agent                        │
│  - 生成UCR DAG草图                     │
└─────────────────────────────────────┘
    ↓
┌─────────────────────────────────────┐
│  知识检索Agent (RAG)                  │
│  - 从39个UCR协议中检索相关示例          │
└─────────────────────────────────────┘
    ↓
┌─────────────────────────────────────┐
│  代码生成Agent                        │
│  - 生成完整UCR DAG                    │
└─────────────────────────────────────┘
    ↓
┌─────────────────────────────────────┐
│  验证优化Agent                        │
│  - 验证DAG结构和语义                   │
└─────────────────────────────────────┘
    ↓
UCR DAG (可直接用于UCR仿真器)
```

---

## UCR知识库

包含39个来自UCR Microfluidics Lab的协议：

### PCR协议
- PCR, PCRDilute

### 体外诊断
- InVitro_Ex1_2s_2r ~ InVitro_Ex5_4s_4r

### 蛋白质分析
- Protein, ProteinDilute
- ProteinSplit系列 (20+个)

### 基准测试
- CoDos5React2, Gorma23, Remia系列, griffith

---

## 与UCR仿真器集成

生成的UCR DAG可直接用于UCR仿真器：

```bash
# 保存生成的DAG到文件
echo "生成的DAG内容" > my_protocol.txt

# 使用UCR仿真器运行
# (需要UCR MFSimStatic框架)
```

---

## 引用

UCR Microfluidics Lab: https://github.com/UCRMicrofluidics/MFSimStatic

---

## 许可证

MIT License
