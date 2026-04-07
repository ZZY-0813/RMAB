# 🚀 RMAB框架 (UCR DAG版本) - 从这里开始

欢迎使用RMAB框架！这是一个基于RAG与多Agent协同的DMFB自然语言编程框架。

## 📦 你下载了什么？

这个压缩包包含：
- **RMAB框架源代码** - 完整的四Agent协同系统
- **UCR协议知识库** - 39个来自UCR Microfluidics Lab的真实协议
- **详细文档** - 从快速开始到深度说明的完整指南

## ⚡ 5分钟快速开始

### 第一步：解压

```bash
# 解压到任意目录
tar -xzf RMAB框架-UCR版本-完整包.tar.gz

# 进入项目目录
cd rmab-framework
```

### 第二步：安装依赖

```bash
# 创建虚拟环境
python3 -m venv venv

# 激活虚拟环境
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

### 第三步：配置API密钥

```bash
# 复制模板
cp .env.example .env

# 编辑 .env 文件，填入你的OpenAI API密钥
nano .env
```

### 第四步：运行

```bash
python3 src/main_ucr.py
```

## 📚 文档导航

根据你的需求选择阅读：

| 文档 | 适合谁 | 内容 |
|------|--------|------|
| **快速开始.md** | 所有人 | 5分钟上手指南 |
| **详细运行指南.md** | 需要完整说明的人 | 每一步的详细说明 |
| **修改说明-UCR版本.md** | 开发者 | 框架修改的技术细节 |
| **RMAB实现指南.md** | 研究者 | 原论文实现指南 |

## 🎯 输出示例

输入：
```
混合Plasma和Glucose，然后检测
```

输出：
```
DAGNAME (MixDetect)
NODE (1, DISPENSE, Plasma, 10, DIS1)
EDGE (1, 3)
NODE (2, DISPENSE, Glucose, 10, DIS2)
EDGE (2, 3)
NODE (3, MIX, 2, 5, MIX1)
EDGE (3, 4)
NODE (4, DETECT, 1, 5, DET1)
EDGE (4, 5)
NODE (5, OUTPUT, output, OUT1)
```

## 🔑 获取API密钥

1. 访问 https://platform.openai.com/
2. 登录你的OpenAI账号
3. 点击左侧 "API keys"
4. 点击 "Create new secret key"
5. 复制密钥到 `.env` 文件

## ❓ 遇到问题？

1. 先运行环境检查：`python3 scripts/check_environment.py`
2. 查看 `详细运行指南.md` 的"常见问题排查"部分
3. 确认Python版本 >= 3.10
4. 确认虚拟环境已激活

## 📂 项目结构

```
rmab-framework/
├── src/                    # 源代码
│   ├── main_ucr.py        # 主程序 ⭐
│   ├── agents/            # Agent实现
│   └── models/            # 数据模型
├── knowledge_base/        # 知识库
│   └── ucr/              # 39个UCR协议
├── scripts/               # 工具脚本
├── requirements.txt       # 依赖列表
└── .env.example          # 环境变量模板
```

## 🎉 开始使用

现在就开始吧！运行：

```bash
python3 src/main_ucr.py
```

祝你使用愉快！
