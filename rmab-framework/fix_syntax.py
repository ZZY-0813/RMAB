#!/usr/bin/env python3
"""修复codegen_agent_ucr.py中的语法错误"""

with open('src/agents/codegen_agent_ucr.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 修复1: 添加 structure_issues_text 定义（在 refs_text 循环之后）
old_pattern1 = '''        # 获取知识包信息
        knowledge = context.knowledge or {}
        protocols = knowledge.get("reference_protocols", [])
        refs_text = ""
        for i, p in enumerate(protocols[:2], 1):
            refs_text += f"\\n## 参考协议{i}: {p.get('name', 'Unknown')}\\n"
            refs_text += p.get('content', '')[:400] + "\\n"
        
        prompt = ChatPromptTemplate.from_messages(['''

new_pattern1 = '''        # 获取知识包信息
        knowledge = context.knowledge or {}
        protocols = knowledge.get("reference_protocols", [])
        refs_text = ""
        for i, p in enumerate(protocols[:2], 1):
            refs_text += f"\\n## 参考协议{i}: {p.get('name', 'Unknown')}\\n"
            refs_text += p.get('content', '')[:400] + "\\n"
        
        # 构建结构问题提示（避免f-string中的反斜杠问题）
        structure_issues_text = "\\n".join([f"- {issue}" for issue in structure_issues])
        
        prompt = ChatPromptTemplate.from_messages(['''

if old_pattern1 in content:
    content = content.replace(old_pattern1, new_pattern1)
    print("修复1: 添加 structure_issues_text 定义")
else:
    print("警告: 修复1的模式未找到")

# 修复2: 替换 f-string 中的表达式
old_pattern2 = '{""".join([f"- {issue}\\n" for issue in structure_issues])}"""),'
new_pattern2 = '{structure_issues_text}"""),'

if old_pattern2 in content:
    content = content.replace(old_pattern2, new_pattern2)
    print("修复2: 替换f-string中的表达式")
else:
    # 尝试另一种可能的模式
    old_pattern2b = '{""".join([f"- {issue}\\n" for issue in structure_issues])}"""),'
    if old_pattern2b in content:
        content = content.replace(old_pattern2b, new_pattern2)
        print("修复2b: 替换f-string中的表达式（模式2）")
    else:
        print("警告: 修复2的模式未找到，尝试查找...")
        # 查找包含 join 和 structure_issues 的行
        lines = content.split('\n')
        for i, line in enumerate(lines):
            if 'join' in line and 'structure_issues' in line and 'issue' in line:
                print(f"  找到可能的行 {i+1}: {line[:80]}...")

with open('src/agents/codegen_agent_ucr.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("完成!")
