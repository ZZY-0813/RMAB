"""
RMAB框架全局配置

统一管理数据库路径、模型配置等
"""

import os


class Config:
    """
    全局配置类
    """

    # 项目根目录
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    # 数据库配置
    CHROMA_DB_DIR = os.path.join(BASE_DIR, 'chroma_db')
    BM25_INDEX_DIR = os.path.join(CHROMA_DB_DIR, 'bm25_index')

    # 知识库配置
    KNOWLEDGE_BASE_DIR = os.path.join(BASE_DIR, 'knowledge_base')
    UCR_DIR = os.path.join(KNOWLEDGE_BASE_DIR, 'ucr')

    # 嵌入模型配置
    EMBEDDING_MODEL = "BAAI/bge-large-zh-v1.5"
    EMBEDDING_LANGUAGE = "zh"

    # LLM配置
    DEFAULT_LLM_MODEL = "moonshot-v1-8k"
    LLM_TEMPERATURE = 0.2

    # 检索配置
    DEFAULT_TOP_K = 5
    DENSE_RETRIEVAL_WEIGHT = 0.6
    SPARSE_RETRIEVAL_WEIGHT = 0.4

    # 工作流配置
    MAX_ITERATIONS = 3
    MAX_SYNTAX_ATTEMPTS = 3

    @classmethod
    def ensure_dirs(cls):
        """确保所有必要的目录都存在"""
        dirs = [
            cls.CHROMA_DB_DIR,
            cls.BM25_INDEX_DIR,
            cls.KNOWLEDGE_BASE_DIR,
            cls.UCR_DIR,
        ]
        for d in dirs:
            os.makedirs(d, exist_ok=True)

    @classmethod
    def get_chroma_db_path(cls) -> str:
        """获取ChromaDB路径（优先使用已存在的）"""
        # 检查多个可能的位置
        possible_paths = [
            cls.CHROMA_DB_DIR,
            os.path.join(os.getcwd(), 'chroma_db'),
            os.path.join(os.path.dirname(__file__), 'chroma_db'),
        ]

        for path in possible_paths:
            if os.path.exists(path):
                # 检查是否包含有效数据
                sqlite_path = os.path.join(path, 'chroma.sqlite3')
                if os.path.exists(sqlite_path):
                    return path

        # 默认返回配置的路径
        return cls.CHROMA_DB_DIR


# 实例化配置
config = Config()
