#!/usr/bin/env python3
"""
构建Biocode知识库
"""

import os
import sys
import json

# 添加src到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from rag.embedder import Embedder
from rag.vector_store import VectorStore


def build_primitives_kb():
    """构建原语知识库"""
    
    primitives = [
        {
            "id": "prim_create",
            "type": "primitive",
            "name": "create",
            "syntax": "create((x, y))",
            "description": "在指定电极位置创建液滴",
            "content": """
操作: create(location)
功能: 在指定位置创建液滴
参数:
  - location: 位置坐标 (x, y)
示例:
  droplet d1 = create((10, 10))
  droplet d2 = create((20, 20))
注意事项:
  - 位置必须在芯片范围内
  - 该位置不能已被占用
  - 创建后液滴体积为默认体积
"""
        },
        {
            "id": "prim_move",
            "type": "primitive",
            "name": "move",
            "syntax": "move(droplet, (x, y))",
            "description": "移动液滴到目标位置",
            "content": """
操作: move(droplet, location)
功能: 移动液滴到指定位置
参数:
  - droplet: 液滴变量
  - location: 目标位置 (x, y)
示例:
  move(d1, (30, 30))
  move(sample, target_zone.center)
注意事项:
  - 路径必须畅通，无障碍物
  - 避免与其他液滴碰撞
  - 移动时间取决于距离
"""
        },
        {
            "id": "prim_split",
            "type": "primitive",
            "name": "split",
            "syntax": "split(droplet, (x1, y1), (x2, y2))",
            "description": "将液滴分裂为两个",
            "content": """
操作: split(droplet, loc1, loc2)
功能: 分裂液滴为两个
参数:
  - droplet: 要分裂的液滴
  - loc1, loc2: 两个目标位置
示例:
  split(d1, (15, 15), (25, 15))
注意事项:
  - 分裂后两个子液滴体积相等
  - 目标位置必须相邻
  - 原液滴消失
"""
        },
        {
            "id": "prim_merge",
            "type": "primitive",
            "name": "merge",
            "syntax": "merge(d1, d2, (x, y))",
            "description": "合并两个液滴",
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
  - 原有两个液滴消失
"""
        },
        {
            "id": "prim_mix",
            "type": "primitive",
            "name": "mix",
            "syntax": "mix(droplet, duration)",
            "description": "混合液滴内容物",
            "content": """
操作: mix(droplet, duration)
功能: 混合液滴内容物
参数:
  - droplet: 液滴变量
  - duration: 混合时间 (如 5s, 1min)
示例:
  mix(d1, 5s)
  mix(sample, 30s)
注意事项:
  - 需要混合器模块
  - 混合时间影响混合效果
  - 液滴位置不变
"""
        },
        {
            "id": "prim_heat",
            "type": "primitive",
            "name": "heat",
            "syntax": "heat(droplet, temperature, duration)",
            "description": "加热液滴到指定温度",
            "content": """
操作: heat(droplet, temperature, duration)
功能: 加热液滴到指定温度并保持
参数:
  - droplet: 液滴变量
  - temperature: 目标温度 (如 95°C, 60°C)
  - duration: 持续时间 (如 30s, 5min)
示例:
  heat(d1, 95°C, 30s)
  heat(sample, 60°C, 5min)
注意事项:
  - 需要加热器模块
  - 温度范围: 4°C - 100°C
  - 加热速率有限
"""
        },
        {
            "id": "prim_cool",
            "type": "primitive",
            "name": "cool",
            "syntax": "cool(droplet, temperature, duration)",
            "description": "冷却液滴到指定温度",
            "content": """
操作: cool(droplet, temperature, duration)
功能: 冷却液滴到指定温度并保持
参数:
  - droplet: 液滴变量
  - temperature: 目标温度 (如 4°C, 25°C)
  - duration: 持续时间
示例:
  cool(d1, 4°C, 30s)
  cool(sample, 25°C, 1min)
注意事项:
  - 需要冷却模块
  - 冷却速率有限
  - 最低温度受限于硬件
"""
        },
        {
            "id": "prim_hold",
            "type": "primitive",
            "name": "hold",
            "syntax": "hold(droplet, temperature, duration)",
            "description": "在指定温度保温",
            "content": """
操作: hold(droplet, temperature, duration)
功能: 在指定温度保持液滴
参数:
  - droplet: 液滴变量
  - temperature: 目标温度
  - duration: 持续时间
示例:
  hold(d1, 37°C, 10min)
  hold(sample, 25°C, 30min)
注意事项:
  - 用于孵育、反应等
  - 温度控制精度高
  - 常用于生物实验
"""
        },
        {
            "id": "prim_sense",
            "type": "primitive",
            "name": "sense",
            "syntax": "sense(droplet, type)",
            "description": "检测液滴",
            "content": """
操作: sense(droplet, type)
功能: 对液滴进行检测分析
参数:
  - droplet: 液滴变量
  - type: 检测类型 (fluorescence, absorbance, electrochemical)
示例:
  sense(d1, fluorescence)
  sense(sample, absorbance)
注意事项:
  - 需要检测器模块
  - 检测时间取决于类型
  - 液滴位置不变
"""
        },
        {
            "id": "prim_image",
            "type": "primitive",
            "name": "image",
            "syntax": "image(droplet)",
            "description": "液滴成像",
            "content": """
操作: image(droplet)
功能: 对液滴进行光学成像
参数:
  - droplet: 液滴变量
示例:
  image(d1)
  image(sample)
注意事项:
  - 需要成像模块
  - 成像时间较短
  - 可用于形态分析
"""
        },
        {
            "id": "prim_loop",
            "type": "primitive",
            "name": "repeat",
            "syntax": "repeat(n) { ... }",
            "description": "循环控制",
            "content": """
操作: repeat(n) { ... }
功能: 重复执行代码块n次
参数:
  - n: 重复次数 (正整数)
  - ...: 要重复的代码块
示例:
  repeat(30) {
      heat(d1, 95°C, 30s)
      cool(d1, 55°C, 30s)
      heat(d1, 72°C, 45s)
  }
注意事项:
  - n必须是正整数
  - 循环体内可以嵌套其他结构
  - 常用于PCR等循环实验
"""
        },
        {
            "id": "prim_seq",
            "type": "primitive",
            "name": "seq",
            "syntax": "seq { ... }",
            "description": "顺序执行块",
            "content": """
操作: seq { ... }
功能: 顺序执行代码块中的操作
参数:
  - ...: 要顺序执行的代码块
示例:
  seq {
      move(d1, (20, 20))
      heat(d1, 95°C, 30s)
      cool(d1, 55°C, 30s)
  }
注意事项:
  - 操作按顺序依次执行
  - 前一个操作完成后才执行下一个
  - 默认执行方式
"""
        },
        {
            "id": "prim_par",
            "type": "primitive",
            "name": "par",
            "syntax": "par { ... }",
            "description": "并行执行块",
            "content": """
操作: par { ... }
功能: 并行执行代码块中的操作
参数:
  - ...: 要并行执行的代码块
示例:
  par {
      heat(d1, 95°C, 30s)
      move(d2, (40, 40))
  }
注意事项:
  - 操作同时执行
  - 需要足够的资源
  - 可提高执行效率
"""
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
            "description": "标准PCR温度循环协议",
            "content": "PCR扩增协议示例 - 30个循环",
            "code": """// PCR扩增协议
chip dmfb {
    size = (64, 64)
}

region sample_zone = (10, 10):(20, 20)
region pcr_zone = (25, 30):(35, 40)

module heater1 = heater at (28, 32)
module heater2 = heater at (32, 32)
module detector1 = detector at (30, 35)

// 创建样品液滴
droplet sample = create(sample_zone.center)

// 移动到PCR区域
move(sample, pcr_zone.center)

// PCR循环 - 30次
repeat(30) {
    par {
        // 变性阶段: 95°C, 30秒
        heat(sample, 95°C, 30s)
    }
    
    par {
        // 退火阶段: 55°C, 30秒
        cool(sample, 55°C, 30s)
    }
    
    par {
        // 延伸阶段: 72°C, 45秒
        heat(sample, 72°C, 45s)
    }
}

// 最终检测
sense(sample, fluorescence)
image(sample)

// 约束
deadline(90min)
"""
        },
        {
            "id": "ex_elisa",
            "type": "example",
            "name": "ELISA检测",
            "description": "酶联免疫吸附测定",
            "content": "ELISA检测协议示例",
            "code": """// ELISA检测协议
chip dmfb {
    size = (64, 64)
}

region sample_zone = (10, 10):(20, 20)
region reagent_zone = (30, 10):(40, 20)
region reaction_zone = (25, 30):(35, 40)
region wash_zone = (45, 30):(55, 40)

module heater1 = heater at (30, 35)
module detector1 = detector at (50, 35)

// 创建样品和试剂液滴
droplet sample = create(sample_zone.center)
droplet reagent = create(reagent_zone.center)

// 移动到反应区域
seq {
    move(sample, reaction_zone.center)
    move(reagent, reaction_zone.center)
    
    // 合并并混合
    droplet mixture = merge(sample, reagent, reaction_zone.center)
    mix(mixture, 10s)
    
    // 孵育
    heat(mixture, 37°C, 30min)
}

// 洗涤 - 3次
repeat(3) {
    droplet wash_buffer = create(wash_zone.center)
    droplet mixture = merge(mixture, wash_buffer, reaction_zone.center)
    mix(mixture, 5s)
    move(mixture, reaction_zone.center)
}

// 检测
sense(mixture, absorbance)
image(mixture)
"""
        },
        {
            "id": "ex_drug_screen",
            "type": "example",
            "name": "药物筛选",
            "description": "并行药物筛选实验",
            "content": "8x8样品矩阵并行筛选",
            "code": """// 药物筛选 - 8x8矩阵
chip dmfb {
    size = (64, 64)
}

// 并行处理64个样品
par {
    // 第一行
    droplet s1 = create((5, 5))
    droplet r1 = create((5, 15))
    droplet m1 = merge(s1, r1, (10, 10))
    mix(m1, 5s)
    sense(m1, fluorescence)
    
    droplet s2 = create((15, 5))
    droplet r2 = create((15, 15))
    droplet m2 = merge(s2, r2, (20, 10))
    mix(m2, 5s)
    sense(m2, fluorescence)
    
    // ... 更多样品
}
"""
        },
        {
            "id": "ex_cell_culture",
            "type": "example",
            "name": "细胞培养",
            "description": "细胞培养和维护",
            "content": "细胞培养协议示例",
            "code": """// 细胞培养协议
chip dmfb {
    size = (64, 64)
}

region cell_zone = (20, 20):(40, 40)

module heater1 = heater at (30, 30)

// 创建细胞悬液液滴
droplet cells = create(cell_zone.center)

// 培养条件
seq {
    // 37°C培养
    hold(cells, 37°C, 24h)
    
    // 定期观察
    repeat(12) {
        image(cells)
        hold(cells, 37°C, 2h)
    }
    
    // 最终分析
    sense(cells, fluorescence)
}
"""
        }
    ]
    
    return examples


def build_constraints_kb():
    """构建约束规则知识库"""
    
    constraints = [
        {
            "id": "cons_temp_range",
            "type": "constraint",
            "name": "温度范围约束",
            "content": "温度必须在4°C到100°C之间"
        },
        {
            "id": "cons_chip_size",
            "type": "constraint",
            "name": "芯片尺寸约束",
            "content": "位置坐标必须在芯片尺寸范围内"
        },
        {
            "id": "cons_droplet_volume",
            "type": "constraint",
            "name": "液滴体积约束",
            "content": "液滴体积必须在合理范围内，避免溢出"
        },
        {
            "id": "cons_resource_conflict",
            "type": "constraint",
            "name": "资源冲突约束",
            "content": "同一时间同一资源只能被一个操作使用"
        }
    ]
    
    return constraints


def main():
    """主函数"""
    print("="*60)
    print("  构建Biocode知识库")
    print("="*60)
    print()
    
    # 1. 收集文档
    print("收集文档...")
    documents = []
    
    primitives = build_primitives_kb()
    documents.extend(primitives)
    print(f"  - 原语定义: {len(primitives)} 个")
    
    examples = build_examples_kb()
    documents.extend(examples)
    print(f"  - 示例程序: {len(examples)} 个")
    
    constraints = build_constraints_kb()
    documents.extend(constraints)
    print(f"  - 约束规则: {len(constraints)} 个")
    
    print(f"\n共 {len(documents)} 个文档")
    print()
    
    # 2. 初始化嵌入模型
    print("初始化嵌入模型...")
    embedder = Embedder()
    print(f"  - 模型: {embedder.model_name}")
    print(f"  - 维度: {embedder.dimension}")
    print()
    
    # 3. 生成嵌入
    print("生成嵌入向量...")
    for i, doc in enumerate(documents):
        if i % 10 == 0:
            print(f"  处理中... {i}/{len(documents)}")
        
        try:
            embedding = embedder.encode(doc["content"])
            doc["embedding"] = embedding
        except Exception as e:
            print(f"  错误: 文档 {doc.get('id')} 编码失败: {e}")
    
    print(f"  完成: {len(documents)} 个文档")
    print()
    
    # 4. 存储到向量数据库
    print("存储到向量数据库...")
    vector_store = VectorStore()
    vector_store.add_documents(documents)
    vector_store.persist()
    
    count = vector_store.count()
    print(f"  - 存储文档数: {count}")
    print(f"  - 存储路径: ./chroma_db")
    print()
    
    # 5. 保存JSON备份
    print("保存JSON备份...")
    kb_dir = "knowledge_base"
    os.makedirs(kb_dir, exist_ok=True)
    
    # 保存原语
    with open(os.path.join(kb_dir, "primitives.json"), "w", encoding="utf-8") as f:
        json.dump(primitives, f, ensure_ascii=False, indent=2)
    
    # 保存示例
    with open(os.path.join(kb_dir, "examples.json"), "w", encoding="utf-8") as f:
        json.dump(examples, f, ensure_ascii=False, indent=2)
    
    # 保存约束
    with open(os.path.join(kb_dir, "constraints.json"), "w", encoding="utf-8") as f:
        json.dump(constraints, f, ensure_ascii=False, indent=2)
    
    print(f"  - 原语: {kb_dir}/primitives.json")
    print(f"  - 示例: {kb_dir}/examples.json")
    print(f"  - 约束: {kb_dir}/constraints.json")
    print()
    
    print("="*60)
    print("  知识库构建完成!")
    print("="*60)
    print()
    print("使用方法:")
    print("  python3 src/main.py")
    print()


if __name__ == "__main__":
    main()
