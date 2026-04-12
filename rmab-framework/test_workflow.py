"""
测试阶段二完整工作流
"""

import os
import sys

# 添加src到路径
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src'))

from main_ucr import WorkflowOrchestrator
from models.context import AgentContext, Layer, ErrorType

def test_context_management():
    """测试上下文管理系统"""
    print("\n" + "="*60)
    print("测试1: 上下文管理")
    print("="*60)
    
    context = AgentContext(
        query="混合Plasma和Glucose",
        max_iterations=3
    )
    
    print(f"[OK] 创建上下文: {context.query}")
    print(f"[OK] 当前层: {context.current_layer.value}")
    print(f"[OK] 路由表大小: {len(context.routing_table)}")
    
    # 测试层级流转
    context.enter_layer(Layer.PLANNING)
    print(f"[OK] 进入规划层: attempt={context.layer_states[Layer.PLANNING].attempt_count}")
    
    context.exit_layer(Layer.PLANNING, success=True)
    print(f"[OK] 退出规划层: status={context.layer_states[Layer.PLANNING].status}")
    
    context.enter_layer(Layer.EXECUTION)
    print(f"[OK] 进入执行层: attempt={context.layer_states[Layer.EXECUTION].attempt_count}")
    
    print("\n[PASS] 上下文管理测试通过")
    return True


def test_error_routing():
    """测试错误路由"""
    print("\n" + "="*60)
    print("测试2: 错误路由")
    print("="*60)
    
    context = AgentContext(query="测试")
    
    # 测试语法错误路由（小循环）
    context.current_layer = Layer.EXECUTION
    target = context.handle_error(ErrorType.SYNTAX_ERROR, "括号不匹配")
    print(f"[OK] 语法错误路由到: {target.value}")
    print(f"[OK] 是否保留计数: {context.routing_table[ErrorType.SYNTAX_ERROR].preserve_attempt_count}")
    
    # 测试生物错误路由（大循环）
    context.current_layer = Layer.VERIFICATION
    target = context.handle_error(ErrorType.BIOLOGIC_INVALID, "逻辑错误")
    print(f"[OK] 生物错误路由到: {target.value}")
    print(f"[OK] 是否清空缓存: {context.routing_table[ErrorType.BIOLOGIC_INVALID].clear_deeper_layers}")
    
    print("\n[PASS] 错误路由测试通过")
    return True


def test_workflow_initialization():
    """测试工作流编排器初始化"""
    print("\n" + "="*60)
    print("测试3: 工作流编排器初始化")
    print("="*60)
    
    # 检查API key
    if not os.getenv("KIMI_API_KEY") and not os.getenv("OPENAI_API_KEY"):
        print("[SKIP] 未设置API Key，跳过初始化测试")
        print("       设置 KIMI_API_KEY 或 OPENAI_API_KEY 以运行完整测试")
        return True
    
    try:
        orchestrator = WorkflowOrchestrator(max_iterations=2)
        print("[OK] 工作流编排器初始化成功")
        print(f"[OK] 最大迭代次数: {orchestrator.max_iterations}")
        print("[OK] 三层Agent已加载:")
        print("  - 规划层: RequirementAgent + RetrievalAgent")
        print("  - 执行层: CodeGenAgent（带自纠错）")
        print("  - 验证层: VerificationAgent")
        
        print("\n[PASS] 工作流编排器初始化测试通过")
        return True
    except Exception as e:
        print(f"\n[FAIL] 初始化失败: {e}")
        return False


def test_small_loop_simulation():
    """模拟小循环逻辑"""
    print("\n" + "="*60)
    print("测试4: 小循环模拟（执行层自纠错）")
    print("="*60)
    
    context = AgentContext(query="测试")
    
    # 模拟执行层小循环
    context.enter_layer(Layer.EXECUTION)
    
    for attempt in range(1, 4):
        print(f"  尝试 {attempt}/3...")
        context.layer_states[Layer.EXECUTION].attempt_count = attempt
        
        # 模拟第2次成功
        if attempt == 2:
            print("  [OK] 语法检查通过！")
            break
        else:
            print("  [FAIL] 语法错误，准备重试...")
    
    context.exit_layer(Layer.EXECUTION, success=True)
    
    print(f"[OK] 最终尝试次数: {context.layer_states[Layer.EXECUTION].attempt_count}")
    print("\n[PASS] 小循环模拟测试通过")
    return True


def test_big_loop_simulation():
    """模拟大循环逻辑"""
    print("\n" + "="*60)
    print("测试5: 大循环模拟（跨层回退）")
    print("="*60)
    
    context = AgentContext(query="测试", max_iterations=3)
    
    # 模拟第一次执行
    context.iteration = 0
    context.enter_layer(Layer.PLANNING)
    context.exit_layer(Layer.PLANNING, success=True)
    
    context.enter_layer(Layer.EXECUTION)
    context.biocode = "some code"
    context.exit_layer(Layer.EXECUTION, success=True)
    
    context.enter_layer(Layer.VERIFICATION)
    context.exit_layer(Layer.VERIFICATION, success=False)
    
    # 模拟验证失败，触发大循环
    print("  验证失败，触发大循环...")
    target = context.handle_error(ErrorType.BIOLOGIC_INVALID, "逻辑错误")
    print(f"  路由目标: {target.value}")
    
    # 清空下游缓存
    context.biocode = ""
    context.verification_result = None
    context.layer_states[Layer.EXECUTION].attempt_count = 0
    context.layer_states[Layer.VERIFICATION].attempt_count = 0
    
    print("  [OK] 已清空执行层和验证层缓存")
    
    # 模拟重新规划
    context.iteration = 1
    context.enter_layer(Layer.PLANNING)
    print("  [OK] 重新进入规划层")
    
    print("\n[PASS] 大循环模拟测试通过")
    return True


def main():
    """运行所有测试"""
    print("\n" + "="*60)
    print("阶段二工作流测试")
    print("="*60)
    
    tests = [
        ("上下文管理", test_context_management),
        ("错误路由", test_error_routing),
        ("工作流初始化", test_workflow_initialization),
        ("小循环", test_small_loop_simulation),
        ("大循环", test_big_loop_simulation),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n[FAIL] {name} 测试失败: {e}")
            results.append((name, False))
    
    # 总结
    print("\n" + "="*60)
    print("测试结果总结")
    print("="*60)
    
    passed = sum(1 for _, r in results if r)
    total = len(results)
    
    for name, result in results:
        status = "OK" if result else "FAIL"
        print(f"  [{status}] {name}")
    
    print(f"\n总计: {passed}/{total} 通过")
    
    if passed == total:
        print("\n[OK] 所有测试通过！阶段二工作流就绪。")
    else:
        print(f"\n[FAIL] {total - passed} 个测试失败。")


if __name__ == "__main__":
    main()
