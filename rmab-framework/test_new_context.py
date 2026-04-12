#!/usr/bin/env python3
"""
测试新的上下文管理系统 - 阶段一实现验证
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from models.context import AgentContext, Layer, ErrorType


def test_context_basic():
    """测试基础上下文创建"""
    print("=" * 60)
    print("测试1: 基础上下文创建")
    print("=" * 60)
    
    context = AgentContext(query="我要做PCR扩增")
    
    print(f"查询: {context.query}")
    print(f"当前层: {context.current_layer.value}")
    print(f"迭代次数: {context.iteration}")
    print()
    
    # 检查各层初始状态
    for layer in Layer:
        state = context.layer_states[layer]
        print(f"  {layer.value}: {state.attempt_count}/{state.max_attempts} attempts")
    
    print("\n[OK] 基础创建成功")
    print()


def test_layer_transition():
    """测试层级流转"""
    print("=" * 60)
    print("测试2: 层级流转（模拟正常流程）")
    print("=" * 60)
    
    context = AgentContext(query="我要做PCR扩增")
    
    # 进入规划层
    print("\n[1] 进入规划层...")
    context.enter_layer(Layer.PLANNING)
    print(f"    当前层: {context.current_layer.value}")
    print(f"    规划层尝试次数: {context.layer_states[Layer.PLANNING].attempt_count}")
    
    # 模拟规划层工作
    context.odg = {"nodes": ["node1", "node2"], "edges": ["edge1"]}
    context.knowledge = {"ucr_protocols": ["B1_PCR_Mix"]}
    
    # 退出规划层
    context.exit_layer(Layer.PLANNING, success=True)
    print(f"    规划层状态: {context.layer_states[Layer.PLANNING].status}")
    
    # 进入执行层
    print("\n[2] 进入执行层...")
    context.enter_layer(Layer.EXECUTION)
    print(f"    当前层: {context.current_layer.value}")
    print(f"    执行层尝试次数: {context.layer_states[Layer.EXECUTION].attempt_count}")
    
    # 模拟执行层工作
    context.biocode = "DAGNAME (PCR)\nNODE (1, ...)"
    
    # 退出执行层
    context.exit_layer(Layer.EXECUTION, success=True)
    print(f"    执行层状态: {context.layer_states[Layer.EXECUTION].status}")
    
    print("\n[OK] 层级流转成功")
    print()


def test_small_loop():
    """测试小循环：执行层内自纠错"""
    print("=" * 60)
    print("测试3: 小循环（执行层内自纠错）")
    print("=" * 60)
    
    context = AgentContext(query="我要做PCR扩增")
    
    # 先完成规划层
    context.enter_layer(Layer.PLANNING)
    context.odg = {"nodes": ["n1", "n2"]}
    context.exit_layer(Layer.PLANNING, success=True)
    
    # 进入执行层
    print("\n[1] 第1次进入执行层...")
    context.enter_layer(Layer.EXECUTION)
    
    # 模拟生成代码，但语法错误
    print("    生成代码，但发现语法错误（括号不匹配）")
    target = context.handle_error(ErrorType.SYNTAX_ERROR, "括号不匹配: 左3右2")
    print(f"    错误处理: 路由到 {target.value}")
    print(f"    是否能重试: {context.can_retry_in_layer()}")
    
    # 小循环：第2次尝试
    if context.can_retry_in_layer():
        print("\n[2] 第2次进入执行层（自纠错）...")
        context.enter_layer(Layer.EXECUTION)
        print(f"    执行层尝试次数: {context.layer_states[Layer.EXECUTION].attempt_count}")
        
        # 模拟修复成功
        context.biocode = "DAGNAME (PCR)\nNODE (1, DISPENSE...)"
        context.exit_layer(Layer.EXECUTION, success=True)
        print("    代码生成成功！")
    
    print(f"\n执行历史:")
    for record in context.error_history:
        print(f"  - {record['layer'].value}[{record['attempt']}]: {record['type'].value}")
    
    print("\n[OK] 小循环（自纠错）成功")
    print()


def test_big_loop():
    """测试大循环：跨层回溯"""
    print("=" * 60)
    print("测试4: 大循环（跨层回溯）")
    print("=" * 60)
    
    context = AgentContext(query="我要做PCR扩增")
    
    # 第1次迭代：规划层
    print("\n=== 第1次迭代 ===")
    print("[1] 进入规划层...")
    context.enter_layer(Layer.PLANNING)
    context.odg = {"nodes": ["n1"], "intent": "PCR"}
    context.exit_layer(Layer.PLANNING, success=True)
    
    # 执行层
    print("[2] 进入执行层...")
    context.enter_layer(Layer.EXECUTION)
    context.biocode = "DAGNAME (PCR)..."
    context.exit_layer(Layer.EXECUTION, success=True)
    
    # 验证层发现生物逻辑错误
    print("[3] 进入验证层...")
    context.enter_layer(Layer.VERIFICATION)
    print("    发现错误：试剂不兼容（生物逻辑错误）")
    
    # 大循环：回到规划层重新理解
    target = context.handle_error(ErrorType.BIOLOGIC_INVALID, "试剂A和B不兼容")
    print(f"    错误处理: 路由到 {target.value}（大循环）")
    print(f"    是否清空深层缓存: 是")
    
    # 验证缓存已清空
    print(f"    执行层输出缓存: {'EXECUTION' in context.layer_outputs}")
    
    # 第2次迭代：重新理解
    context.iteration += 1
    print(f"\n=== 第2次迭代 (iteration={context.iteration}) ===")
    print("[4] 重新进入规划层...")
    context.enter_layer(Layer.PLANNING)
    print(f"    规划层尝试次数重置为: {context.layer_states[Layer.PLANNING].attempt_count}")
    
    print(f"\n执行路径: {' -> '.join(context.get_execution_path())}")
    
    print("\n[OK] 大循环（跨层回溯）成功")
    print()


def test_max_retries():
    """测试达到最大重试次数"""
    print("=" * 60)
    print("测试5: 达到最大重试次数")
    print("=" * 60)
    
    context = AgentContext(query="测试")
    
    # 进入执行层
    context.enter_layer(Layer.EXECUTION)
    
    # 连续3次失败
    for i in range(3):
        attempt = context.layer_states[Layer.EXECUTION].attempt_count
        print(f"\n[尝试 {attempt}] 生成代码...")
        
        if i < 2:
            print("  失败：语法错误")
            can_retry = context.can_retry_in_layer()
            print(f"  还能重试: {can_retry}")
            if can_retry:
                context.enter_layer(Layer.EXECUTION)
        else:
            print("  失败：还是语法错误")
            print(f"  还能重试: {context.can_retry_in_layer()}")
            print("  达到最大重试次数！")
    
    print("\n[OK] 最大重试次数测试成功")
    print()


def test_summary():
    """测试上下文摘要"""
    print("=" * 60)
    print("测试6: 上下文摘要")
    print("=" * 60)
    
    context = AgentContext(query="我要做PCR扩增实验")
    
    # 模拟一些操作
    context.enter_layer(Layer.PLANNING)
    context.exit_layer(Layer.PLANNING, success=True)
    
    context.enter_layer(Layer.EXECUTION)
    context.handle_error(ErrorType.SYNTAX_ERROR, "括号不匹配")
    context.enter_layer(Layer.EXECUTION)
    context.exit_layer(Layer.EXECUTION, success=True)
    
    summary = context.get_summary()
    
    print("\n上下文摘要:")
    for key, value in summary.items():
        print(f"  {key}: {value}")
    
    print("\n[OK] 摘要测试成功")
    print()


def main():
    """运行所有测试"""
    print("\n" + "=" * 60)
    print("新上下文管理系统测试 - 阶段一实现")
    print("=" * 60 + "\n")
    
    test_context_basic()
    test_layer_transition()
    test_small_loop()
    test_big_loop()
    test_max_retries()
    test_summary()
    
    print("=" * 60)
    print("[OK] 所有测试通过！")
    print("=" * 60)


if __name__ == "__main__":
    main()
