"""
测试错误反馈机制
"""

import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src'))

from main_ucr import WorkflowOrchestrator

# 创建工作流编排器
print("测试错误反馈机制...")
orchestrator = WorkflowOrchestrator(max_iterations=2)

# 测试查询：稀释需要2个输入（样品+稀释液）
query = "稀释样品两次，然后输出"
print(f"\n测试查询: {query}")
print("="*60)

# 执行工作流
try:
    result = orchestrator.execute(query, verbose=True)
    
    print("\n" + "="*60)
    print("结果:")
    print(f"成功: {result['success']}")
    print(f"迭代次数: {result['iterations']}")
    
    if result.get('dag'):
        print(f"\n生成的DAG:\n{result['dag']}")
    
except Exception as e:
    print(f"\n错误: {e}")
    import traceback
    traceback.print_exc()
