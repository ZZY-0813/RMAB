#!/usr/bin/env python3
"""
环境检查脚本

检查RMAB框架运行环境是否正确配置
"""

import sys
import os
import subprocess


def check_python_version():
    """检查Python版本"""
    print("=" * 60)
    print("检查Python版本...")
    
    version = sys.version_info
    print(f"  当前Python版本: {version.major}.{version.minor}.{version.micro}")
    
    if version.major >= 3 and version.minor >= 10:
        print("  ✓ Python版本符合要求 (>= 3.10)")
        return True
    else:
        print("  ✗ Python版本太低，需要 >= 3.10")
        return False


def check_virtual_env():
    """检查虚拟环境"""
    print("\n" + "=" * 60)
    print("检查虚拟环境...")
    
    in_venv = hasattr(sys, 'real_prefix') or (
        hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix
    )
    
    if in_venv:
        print(f"  ✓ 虚拟环境已激活")
        print(f"  虚拟环境路径: {sys.prefix}")
        return True
    else:
        print("  ✗ 虚拟环境未激活")
        print("  请运行: source venv/bin/activate")
        return False


def check_dependencies():
    """检查依赖是否安装"""
    print("\n" + "=" * 60)
    print("检查依赖...")
    
    required_packages = [
        'langchain',
        'langchain_openai',
        'openai',
        'rich',
    ]
    
    all_installed = True
    for package in required_packages:
        try:
            __import__(package.replace('-', '_'))
            print(f"  ✓ {package}")
        except ImportError:
            print(f"  ✗ {package} 未安装")
            all_installed = False
    
    if all_installed:
        print("  所有关键依赖已安装")
    else:
        print("  请运行: pip install -r requirements.txt")
    
    return all_installed


def check_env_file():
    """检查.env文件"""
    print("\n" + "=" * 60)
    print("检查环境变量文件...")
    
    env_path = os.path.join(os.path.dirname(__file__), '..', '.env')
    env_example_path = os.path.join(os.path.dirname(__file__), '..', '.env.example')
    
    if os.path.exists(env_path):
        print(f"  ✓ .env 文件存在")
        
        # 检查API密钥
        with open(env_path, 'r') as f:
            content = f.read()
        
        if 'OPENAI_API_KEY=sk-' in content:
            print("  ✓ OPENAI_API_KEY 已设置")
            return True
        elif 'OPENAI_API_KEY=your' in content or 'OPENAI_API_KEY=' not in content:
            print("  ✗ OPENAI_API_KEY 未正确设置")
            print("  请编辑 .env 文件，填入你的API密钥")
            return False
        else:
            print("  ? OPENAI_API_KEY 可能已设置，请确认格式正确")
            return True
    else:
        print(f"  ✗ .env 文件不存在")
        if os.path.exists(env_example_path):
            print(f"  请运行: cp .env.example .env")
            print(f"  然后编辑 .env 文件设置API密钥")
        return False


def check_knowledge_base():
    """检查知识库"""
    print("\n" + "=" * 60)
    print("检查知识库...")
    
    kb_path = os.path.join(os.path.dirname(__file__), '..', 'knowledge_base', 'ucr', 'ucr_original')
    
    if os.path.exists(kb_path):
        files = [f for f in os.listdir(kb_path) if f.endswith('.txt')]
        print(f"  ✓ 知识库目录存在")
        print(f"  找到 {len(files)} 个UCR协议文件")
        return True
    else:
        print(f"  ✗ 知识库目录不存在: {kb_path}")
        return False


def check_src_modules():
    """检查源代码模块"""
    print("\n" + "=" * 60)
    print("检查源代码模块...")
    
    src_path = os.path.join(os.path.dirname(__file__), '..', 'src')
    
    required_files = [
        'main_ucr.py',
        'models/ucr_dag.py',
        'agents/requirement_agent_ucr.py',
        'agents/retrieval_agent_ucr.py',
        'agents/codegen_agent_ucr.py',
        'agents/verification_agent_ucr.py',
    ]
    
    all_exist = True
    for file in required_files:
        file_path = os.path.join(src_path, file)
        if os.path.exists(file_path):
            print(f"  ✓ {file}")
        else:
            print(f"  ✗ {file} 不存在")
            all_exist = False
    
    return all_exist


def main():
    """主函数"""
    print("=" * 60)
    print("  RMAB框架环境检查")
    print("=" * 60)
    
    checks = [
        ("Python版本", check_python_version),
        ("虚拟环境", check_virtual_env),
        ("依赖包", check_dependencies),
        ("环境变量", check_env_file),
        ("知识库", check_knowledge_base),
        ("源代码", check_src_modules),
    ]
    
    results = []
    for name, check_func in checks:
        try:
            result = check_func()
            results.append((name, result))
        except Exception as e:
            print(f"  检查出错: {e}")
            results.append((name, False))
    
    # 总结
    print("\n" + "=" * 60)
    print("检查结果总结")
    print("=" * 60)
    
    all_passed = True
    for name, result in results:
        status = "✓ 通过" if result else "✗ 失败"
        print(f"  {status} - {name}")
        if not result:
            all_passed = False
    
    print("\n" + "=" * 60)
    if all_passed:
        print("  ✓ 所有检查通过！可以运行程序了。")
        print("  运行命令: python3 src/main_ucr.py")
    else:
        print("  ✗ 部分检查未通过，请根据上面的提示修复问题。")
    print("=" * 60)
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
