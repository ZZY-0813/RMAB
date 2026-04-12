"""
测试错误反馈机制修复
"""

import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src'))

from main_ucr import WorkflowOrchestrator

# 创建工作流编排器
print("="*60)
print("测试错误反馈机制修复")
print("="*60)

orchestrator = WorkflowOrchestrator(max_iterations=2)

# 测试查询：稀释需要2个输入（样品+稀释液）
query = "稀释样品两次，然后输出"
print(f"\n测试查询: {query}")
print("-"*60)

# 执行工作流
try:
    result = orchestrator.execute(query, verbose=True)
    
    print("\n" + "="*60)
    print("最终结果:")
    print(f"  成功: {result['success']}")
    print(f"  迭代次数: {result['iterations']}")
    print(f"  执行路径: {' -> '.join(result['metadata'].get('execution_path', []))}")
    
    if result.get('dag'):
        print(f"\n生成的DAG:\n{result['dag']}")
    
    if result['success']:
        print("\n[OK] 测试通过！错误反馈机制正常工作。")
    else:
        print("\n[FAIL] 测试失败。检查日志查看问题。")
    
except Exception as e:
    print(f"\n[ERROR] {e}")
    import traceback
    traceback.print_exc()
