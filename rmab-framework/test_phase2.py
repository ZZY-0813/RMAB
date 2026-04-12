#!/usr/bin/env python3
"""
测试阶段二实现 - 三层决策架构
"""

import os
import sys

# 设置路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

print("="*60)
print("阶段二实现测试")
print("="*60)
print()

# 测试1: 导入新架构组件
print("[测试1] 导入新架构组件...")
try:
    from models.context import AgentContext, Layer, ErrorType
    print(f"  [OK] Layer枚举: {list(Layer)}")
    print(f"  [OK] ErrorType枚举: {list(ErrorType)[:3]}...")  # 只显示前3个
except Exception as e:
    print(f"  [FAIL] 导入失败: {e}")
    sys.exit(1)

print()

# 测试2: 创建上下文
print("[测试2] 创建AgentContext...")
try:
    ctx = AgentContext(query="我要做PCR扩增")
    print(f"  [OK] 当前层: {ctx.current_layer.value}")
    print(f"  [OK] 迭代次数: {ctx.iteration}")
    print(f"  [OK] 路由表大小: {len(ctx.routing_table)}")
except Exception as e:
    print(f"  [FAIL] 创建失败: {e}")
    sys.exit(1)

print()

# 测试3: 层级流转
print("[测试3] 层级流转测试...")
try:
    # 进入规划层
    ctx.enter_layer(Layer.PLANNING)
    print(f"  [OK] 进入规划层: attempt={ctx.layer_states[Layer.PLANNING].attempt_count}")
    
    # 退出规划层
    ctx.exit_layer(Layer.PLANNING, success=True)
    print(f"  [OK] 退出规划层: status={ctx.layer_states[Layer.PLANNING].status}")
    
    # 进入执行层
    ctx.enter_layer(Layer.EXECUTION)
    print(f"  [OK] 进入执行层: attempt={ctx.layer_states[Layer.EXECUTION].attempt_count}")
    
except Exception as e:
    print(f"  [FAIL] 流转失败: {e}")
    import traceback
    traceback.print_exc()

print()

# 测试4: 错误路由
print("[测试4] 错误路由测试...")
try:
    # 模拟语法错误（应该路由到执行层）
    target = ctx.handle_error(ErrorType.SYNTAX_ERROR, "括号不匹配")
    print(f"  [OK] 语法错误路由到: {target.value}")
    print(f"  [OK] 保留计数: {ctx.routing_table[ErrorType.SYNTAX_ERROR].preserve_attempt_count}")
    
    # 模拟生物逻辑错误（应该路由到规划层）
    target = ctx.handle_error(ErrorType.BIOLOGIC_INVALID, "试剂不兼容")
    print(f"  [OK] 生物错误路由到: {target.value}")
    print(f"  [OK] 清空缓存: {ctx.routing_table[ErrorType.BIOLOGIC_INVALID].clear_deeper_layers}")
    
except Exception as e:
    print(f"  [FAIL] 路由失败: {e}")
    import traceback
    traceback.print_exc()

print()

# 测试5: 执行路径
print("[测试5] 执行路径记录...")
try:
    path = ctx.get_execution_path()
    print(f"  [OK] 路径: {' -> '.join(path)}")
    print(f"  [OK] 错误历史: {len(ctx.error_history)} 条")
except Exception as e:
    print(f"  [FAIL] 路径获取失败: {e}")

print()

# 测试6: 摘要信息
print("[测试6] 上下文摘要...")
try:
    summary = ctx.get_summary()
    print(f"  [OK] 查询: {summary['query']}")
    print(f"  [OK] 当前层: {summary['current_layer']}")
    print(f"  [OK] 尝试次数: {summary['layer_attempts']}")
except Exception as e:
    print(f"  [FAIL] 摘要失败: {e}")

print()
print("="*60)
print("阶段二基础组件测试完成!")
print("="*60)
