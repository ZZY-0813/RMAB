#!/usr/bin/env python3
"""
扩展示例：如何向知识库添加更多数据
"""

import os
import sys
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from rag.embedder import Embedder
from rag.vector_store import VectorStore


def add_real_world_protocols():
    """添加真实世界的生物实验协议"""
    
    protocols = [
        {
            "id": "protocol_rt_pcr",
            "type": "example",
            "name": "RT-PCR实时定量",
            "description": "反转录实时定量PCR",
            "content": "RT-PCR协议 - 用于基因表达定量分析",
            "code": """// RT-PCR实时定量协议
chip dmfb {
    size = (64, 64)
}

// 样品准备
droplet rna_sample = create((10, 10))
droplet rt_enzyme = create((10, 20))
droplet primer = create((10, 30))

// 反转录步骤
seq {
    // 混合样品和反转录酶
    move(rna_sample, (30, 20))
    move(rt_enzyme, (30, 20))
    droplet rt_mix = merge(rna_sample, rt_enzyme, (30, 20))
    mix(rt_mix, 10s)
    
    // 反转录: 50°C, 30分钟
    heat(rt_mix, 50°C, 30min)
    
    // 加入引物
    move(primer, (30, 20))
    droplet pcr_mix = merge(rt_mix, primer, (30, 20))
    mix(pcr_mix, 5s)
}

// PCR扩增 (40个循环用于定量)
repeat(40) {
    par { heat(pcr_mix, 95°C, 15s) }   // 变性
    par { cool(pcr_mix, 60°C, 30s) }   // 退火/延伸
}

// 熔解曲线分析
seq {
    heat(pcr_mix, 60°C, 1min)
    repeat(80) {
        sense(pcr_mix, fluorescence)
        heat(pcr_mix, 0.5°C, 1s)  // 逐步升温
    }
}
"""
        },
        {
            "id": "protocol_western_blot",
            "type": "example",
            "name": "Western Blot",
            "description": "蛋白质免疫印迹",
            "content": "Western Blot协议 - 蛋白质检测",
            "code": """// Western Blot协议
chip dmfb {
    size = (64, 64)
}

// 样品制备
droplet protein_sample = create((10, 10))
droplet loading_buffer = create((10, 20))

seq {
    // 混合样品和上样缓冲液
    move(protein_sample, (25, 25))
    move(loading_buffer, (25, 25))
    droplet sample_mix = merge(protein_sample, loading_buffer, (25, 25))
    mix(sample_mix, 5s)
    
    // 95°C变性5分钟
    heat(sample_mix, 95°C, 5min)
    cool(sample_mix, 25°C, 2min)
}

// 电泳分离 (简化为混合和检测)
seq {
    move(sample_mix, (40, 25))
    // 电泳步骤...
    
    // 转膜
    droplet membrane = create((40, 40))
    move(sample_mix, (40, 40))
    
    // 封闭
    droplet blocking_buffer = create((50, 40))
    droplet blocked = merge(sample_mix, blocking_buffer, (45, 40))
    hold(blocked, 25°C, 1h)
}

// 抗体孵育和检测
seq {
    // 一抗孵育
    droplet primary_antibody = create((55, 40))
    droplet ab_mix = merge(blocked, primary_antibody, (50, 40))
    hold(ab_mix, 4°C, 12h)
    
    // 洗涤
    repeat(3) {
        droplet wash = create((55, 45))
        droplet ab_mix = merge(ab_mix, wash, (52, 42))
        move(ab_mix, (50, 40))
    }
    
    // 检测
    sense(ab_mix, fluorescence)
}
"""
        },
        {
            "id": "protocol_dna_sequencing",
            "type": "example",
            "name": "Sanger测序",
            "description": "DNA序列测定",
            "content": "Sanger测序协议",
            "code": """// Sanger测序协议
chip dmfb {
    size = (64, 64)
}

// 反应体系准备
droplet dna_template = create((10, 10))
droplet primer = create((10, 20))
droplet polymerase = create((10, 30))
droplet ddntps = create((10, 40))  // 双脱氧核苷酸

seq {
    // 混合反应体系
    move(dna_template, (30, 25))
    move(primer, (30, 25))
    droplet mix1 = merge(dna_template, primer, (30, 25))
    
    move(polymerase, (30, 25))
    droplet mix2 = merge(mix1, polymerase, (30, 25))
    
    move(ddntps, (30, 25))
    droplet reaction = merge(mix2, ddntps, (30, 25))
    
    mix(reaction, 10s)
}

// 热循环
repeat(30) {
    par { heat(reaction, 96°C, 30s) }   // 变性
    par { cool(reaction, 50°C, 15s) }   // 退火
    par { heat(reaction, 60°C, 4min) }  // 延伸
}

// 终止反应
cool(reaction, 4°C, 5min)

// 检测
image(reaction)
analyze(reaction, sequencing)
"""
        },
        {
            "id": "protocol_cell_sorting",
            "type": "example",
            "name": "细胞分选",
            "description": "基于荧光标记的细胞分选",
            "content": "细胞分选协议",
            "code": """// 细胞分选协议
chip dmfb {
    size = (64, 64)
}

// 细胞悬液
droplet cell_suspension = create((10, 10))
droplet fluorescent_marker = create((10, 20))

// 标记细胞
seq {
    move(cell_suspension, (30, 30))
    move(fluorescent_marker, (30, 30))
    droplet labeled_cells = merge(cell_suspension, fluorescent_marker, (30, 30))
    mix(labeled_cells, 5min)
    hold(labeled_cells, 37°C, 15min)
}

// 检测和分选
par {
    // 检测通道
    seq {
        sense(labeled_cells, fluorescence)
        image(labeled_cells)
        analyze(labeled_cells, classification)
    }
    
    // 分选逻辑
    seq {
        // 根据荧光强度分选
        if (fluorescence > threshold) {
            // 阳性细胞
            move(labeled_cells, (50, 20))
        } else {
            // 阴性细胞
            move(labeled_cells, (50, 40))
        }
    }
}
"""
        }
    ]
    
    return protocols


def add_advanced_primitives():
    """添加高级原语定义"""
    
    primitives = [
        {
            "id": "prim_dispense",
            "type": "primitive",
            "name": "dispense",
            "syntax": "dispense(volume, location)",
            "description": "分配指定体积的液体",
            "content": """
操作: dispense(volume, location)
功能: 从储液池分配指定体积的液体
参数:
  - volume: 体积 (如 10ul, 5nl)
  - location: 目标位置
示例:
  dispense(10ul, (20, 20))
注意事项:
  - 需要连接储液池
  - 体积精度受硬件限制
"""
        },
        {
            "id": "prim_dilute",
            "type": "primitive",
            "name": "dilute",
            "syntax": "dilute(droplet, factor)",
            "description": "稀释液滴",
            "content": """
操作: dilute(droplet, factor)
功能: 按比例稀释液滴
参数:
  - droplet: 液滴变量
  - factor: 稀释倍数
示例:
  dilute(sample, 10)  // 10倍稀释
注意事项:
  - 需要稀释液
  - 稀释后体积增加
"""
        },
        {
            "id": "prim_centrifuge",
            "type": "primitive",
            "name": "centrifuge",
            "syntax": "centrifuge(droplet, rpm, duration)",
            "description": "离心分离",
            "content": """
操作: centrifuge(droplet, rpm, duration)
功能: 离心分离液滴中的组分
参数:
  - droplet: 液滴变量
  - rpm: 转速
  - duration: 持续时间
示例:
  centrifuge(sample, 5000, 5min)
注意事项:
  - 需要离心模块
  - 分离后可能需要分层提取
"""
        },
        {
            "id": "prim_wait",
            "type": "primitive",
            "name": "wait",
            "syntax": "wait(duration)",
            "description": "等待指定时间",
            "content": """
操作: wait(duration)
功能: 等待指定时间
参数:
  - duration: 等待时间
示例:
  wait(5min)
注意事项:
  - 用于时序控制
  - 不消耗资源
"""
        }
    ]
    
    return primitives


def add_domain_knowledge():
    """添加领域知识"""
    
    knowledge = [
        {
            "id": "knowledge_pcr_primer",
            "type": "constraint",
            "name": "PCR引物设计",
            "content": "PCR引物长度应在18-25bp，GC含量40-60%，Tm值55-65°C"
        },
        {
            "id": "knowledge_enzyme_temp",
            "type": "constraint",
            "name": "酶反应温度",
            "content": "Taq DNA聚合酶最适温度72°C，反转录酶最适温度50°C"
        },
        {
            "id": "knowledge_contamination",
            "type": "constraint",
            "name": "防污染",
            "content": "PCR实验需要严格防污染，使用UNG酶处理，分区操作"
        },
        {
            "id": "knowledge_sample_prep",
            "type": "constraint",
            "name": "样品制备",
            "content": "DNA样品浓度应在10-100ng/ul，RNA样品需立即使用或-80°C保存"
        }
    ]
    
    return knowledge


def extend_knowledge_base():
    """扩展现有知识库"""
    
    print("="*60)
    print("  扩展Biocode知识库")
    print("="*60)
    print()
    
    # 收集新文档
    print("收集新文档...")
    new_documents = []
    
    protocols = add_real_world_protocols()
    new_documents.extend(protocols)
    print(f"  - 真实协议: {len(protocols)} 个")
    
    primitives = add_advanced_primitives()
    new_documents.extend(primitives)
    print(f"  - 高级原语: {len(primitives)} 个")
    
    knowledge = add_domain_knowledge()
    new_documents.extend(knowledge)
    print(f"  - 领域知识: {len(knowledge)} 个")
    
    print(f"\n共 {len(new_documents)} 个新文档")
    print()
    
    # 初始化嵌入模型
    print("初始化嵌入模型...")
    embedder = Embedder()
    print(f"  - 模型: {embedder.model_name}")
    print()
    
    # 生成嵌入
    print("生成嵌入向量...")
    for i, doc in enumerate(new_documents):
        if i % 5 == 0:
            print(f"  处理中... {i}/{len(new_documents)}")
        
        try:
            embedding = embedder.encode(doc["content"])
            doc["embedding"] = embedding
        except Exception as e:
            print(f"  错误: 文档 {doc.get('id')} 编码失败: {e}")
    
    print(f"  完成: {len(new_documents)} 个文档")
    print()
    
    # 存储到向量数据库
    print("存储到向量数据库...")
    vector_store = VectorStore()
    
    # 获取现有文档数
    existing_count = vector_store.count()
    print(f"  - 现有文档: {existing_count}")
    
    # 添加新文档
    vector_store.add_documents(new_documents)
    vector_store.persist()
    
    new_count = vector_store.count()
    print(f"  - 添加后文档: {new_count}")
    print(f"  - 新增文档: {new_count - existing_count}")
    print()
    
    # 保存JSON备份
    print("保存JSON备份...")
    kb_dir = "knowledge_base"
    os.makedirs(kb_dir, exist_ok=True)
    
    # 追加到现有文件
    primitives_file = os.path.join(kb_dir, "primitives_extended.json")
    with open(primitives_file, "w", encoding="utf-8") as f:
        json.dump(primitives, f, ensure_ascii=False, indent=2)
    
    protocols_file = os.path.join(kb_dir, "protocols.json")
    with open(protocols_file, "w", encoding="utf-8") as f:
        json.dump(protocols, f, ensure_ascii=False, indent=2)
    
    knowledge_file = os.path.join(kb_dir, "domain_knowledge.json")
    with open(knowledge_file, "w", encoding="utf-8") as f:
        json.dump(knowledge, f, ensure_ascii=False, indent=2)
    
    print(f"  - 原语: {primitives_file}")
    print(f"  - 协议: {protocols_file}")
    print(f"  - 知识: {knowledge_file}")
    print()
    
    print("="*60)
    print("  知识库扩展完成!")
    print("="*60)
    print()
    print("新增内容:")
    print(f"  - {len(protocols)} 个真实实验协议")
    print(f"  - {len(primitives)} 个高级原语")
    print(f"  - {len(knowledge)} 条领域知识")
    print()


if __name__ == "__main__":
    extend_knowledge_base()
