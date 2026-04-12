# 阶段二工作流完整实现指南

## 概述

阶段二实现了基于三层代理架构的工作流系统，包含自校正循环机制。

## 架构设计

### 三层代理架构

```
┌─────────────────────────────────────────────────────────────┐
│                        用户查询                              │
└──────────────────────┬──────────────────────────────────────┘
                       ↓
┌─────────────────────────────────────────────────────────────┐
│  Planning Layer (规划层)                                    │
│  - RequirementAgent: 需求理解 → ODG                          │
│  - RetrievalAgent: 知识检索 → UCR协议                        │
└──────────────────────┬──────────────────────────────────────┘
                       ↓ (大循环回退点)
┌─────────────────────────────────────────────────────────────┐
│  Execution Layer (执行层)                                   │
│  - CodeGenAgent: 代码生成 + 语法自纠错（小循环3次）          │
└──────────────────────┬──────────────────────────────────────┘
                       ↓
┌─────────────────────────────────────────────────────────────┐
│  Verification Layer (验证层)                                │
│  - VerificationAgent: 生物逻辑验证 + 错误分类                │
└──────────────────────┬──────────────────────────────────────┘
                       ↓
                  验证结果
```

### 自校正循环机制

#### 小循环（执行层内）

触发条件：语法错误、格式错误、结构错误

```
执行层尝试1/3: 生成代码 → 语法检查(失败)
      ↓
执行层尝试2/3: 生成代码(带错误反馈) → 语法检查(失败)
      ↓
执行层尝试3/3: 生成代码(带所有错误反馈) → 语法检查(成功)
      ↓
通过，进入验证层
```

**特点：**
- 最多3次尝试
- 保留attempt计数
- 不清空下游缓存
- 错误反馈包含在prompt中

#### 大循环（跨层回退）

触发条件：理解偏差、生物逻辑错误、完整性问题

```
验证层发现理解错误
      ↓
回退到规划层重新理解
      ↓
清空执行层和验证层缓存
      ↓
重新生成代码并验证
```

**特点：**
- 最多3次大循环（可配置）
- 清空下游缓存
- 重新检索知识
- 完整重新规划

## 使用方法

### 1. 运行完整工作流

```bash
cd rmab-framework
python src/main_ucr.py
```

交互式界面：
- 输入 1-4 运行示例查询
- 输入 0 自定义查询
- 输入 q 退出

### 2. 编程方式使用

```python
from src.main_ucr import WorkflowOrchestrator

# 创建工作流编排器
orchestrator = WorkflowOrchestrator(
    llm_model="moonshot-v1-8k",
    max_iterations=3
)

# 执行工作流
result = orchestrator.execute("混合Plasma和Glucose，然后检测")

# 查看结果
print(result["dag"])          # 生成的UCR DAG
print(result["success"])      # 是否验证通过
print(result["iterations"])   # 大循环次数
print(result["metadata"]["execution_path"])  # 执行路径
```

### 3. 运行测试

```bash
# 测试阶段二组件
python test_phase2.py

# 测试完整工作流
python test_workflow.py
```

## 关键文件

| 文件 | 说明 |
|------|------|
| `src/main_ucr.py` | 主程序，包含WorkflowOrchestrator |
| `src/models/context.py` | AgentContext状态机 |
| `src/agents/base_agent.py` | Agent基类 |
| `src/agents/requirement_agent_ucr.py` | 规划层-需求理解 |
| `src/agents/retrieval_agent_ucr.py` | 规划层-知识检索 |
| `src/agents/codegen_agent_ucr.py` | 执行层-代码生成（含小循环） |
| `src/agents/verification_agent_ucr.py` | 验证层-逻辑验证 |

## 配置

### 环境变量

```bash
export KIMI_API_KEY="your-api-key"
export OPENAI_API_BASE="https://api.moonshot.cn/v1"
export MODEL_NAME="moonshot-v1-8k"
```

### 或 .env 文件

```
KIMI_API_KEY=your-api-key
OPENAI_API_BASE=https://api.moonshot.cn/v1
MODEL_NAME=moonshot-v1-8k
```

## 路由表配置

```python
ROUTING_TABLE = {
    # 小循环错误：执行层重试
    ErrorType.SYNTAX_ERROR: RoutingRule(
        target_layer=Layer.EXECUTION,
        clear_deeper_layers=False,
        preserve_attempt_count=True
    ),
    ErrorType.FORMAT_ERROR: RoutingRule(...),
    ErrorType.STRUCTURE_ERROR: RoutingRule(...),
    
    # 大循环错误：回退到规划层
    ErrorType.UNDERSTANDING_MISMATCH: RoutingRule(
        target_layer=Layer.PLANNING,
        clear_deeper_layers=True,
        preserve_attempt_count=False
    ),
    ErrorType.BIOLOGIC_INVALID: RoutingRule(...),
    ErrorType.COMPLETENESS_ISSUE: RoutingRule(...),
}
```

## 输出示例

```
========================================
用户查询
输入: 混合Plasma和Glucose，然后检测
========================================

=== 大循环 1/3 ===

--- 规划层（理解+检索）---
✓ 意图理解: 3 关键词
   关键词: Plasma, Glucose, MIX
✓ 知识检索: 2 个相关协议

--- 执行层（生成+自纠错）---
✓ 代码生成: 一次通过
   生成 15 行DAG代码

--- 验证层（逻辑验证）---
✓ 验证通过！
   节点: 5, 边: 4

执行路径: planning[1] -> execution[1] -> verification[1]

========================================
生成的UCR DAG:
========================================
DAGNAME (MixDetect)
NODE (1, DISPENSE, Plasma, 10, DIS1)
EDGE (1, 3)
NODE (2, DISPENSE, Glucose, 10, DIS2)
EDGE (2, 3)
NODE (3, MIX, 2, 5, MIX1)
EDGE (3, 4)
NODE (4, OUTPUT, output, OUT1)

========================================
执行统计:
大循环次数    1
验证通过      ✓
语法尝试      1
层尝试次数    规划:1 执行:1 验证:1
节点数        5
边数          4
========================================
```

## 调试信息

工作流会自动记录：
- 每层进入/退出状态
- 尝试次数
- 错误历史
- 执行路径

通过 `context.get_execution_path()` 查看完整路径。

## 扩展建议

1. **添加更多层**: 如OptimizationLayer（优化层）
2. **扩展路由表**: 支持更多错误类型
3. **并行检索**: 规划层中并行执行需求理解和知识检索
4. **缓存机制**: 缓存成功的规划结果
5. **人机协作**: 大循环失败时引入人工干预
