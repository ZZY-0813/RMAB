#!/usr/bin/env python3
with open('src/agents/codegen_agent_ucr.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# 替换第559行 (索引558)
lines[558] = '{structure_issues_text}"""),\n'

with open('src/agents/codegen_agent_ucr.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print('Fixed!')
