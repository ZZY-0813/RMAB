"""
文本嵌入模型
基于Sentence Transformers
"""

from typing import List, Union, Tuple
import numpy as np
from sentence_transformers import SentenceTransformer


class Embedder:
    """
    文本嵌入模型
    
    支持多种预训练模型:
    - BAAI/bge-large-zh-v1.5 (中文推荐)
    - sentence-transformers/all-MiniLM-L6-v2 (英文轻量)
    - BAAI/bge-m3 (多语言)
    """
    
    # 推荐模型列表
    RECOMMENDED_MODELS = {
        "zh": "BAAI/bge-large-zh-v1.5",
        "en": "sentence-transformers/all-MiniLM-L6-v2",
        "multilingual": "BAAI/bge-m3"
    }
    
    def __init__(self, model_name: str = None, language: str = "zh"):
        """
        初始化嵌入模型
        
        Args:
            model_name: 模型名称，如果为None则使用推荐模型
            language: 语言 (zh/en/multilingual)
        """
        if model_name is None:
            model_name = self.RECOMMENDED_MODELS.get(language, self.RECOMMENDED_MODELS["zh"])
        
        self.model_name = model_name
        self.language = language
        
        try:
            self.model = SentenceTransformer(model_name)
        except Exception as e:
            raise RuntimeError(f"Failed to load model {model_name}: {e}")
        
        # 获取嵌入维度
        self.dimension = self.model.get_sentence_embedding_dimension()
    
    def encode(self, text: str, normalize: bool = True) -> List[float]:
        """
        编码单个文本
        
        Args:
            text: 输入文本
            normalize: 是否归一化
            
        Returns:
            嵌入向量
        """
        if not text or not isinstance(text, str):
            text = ""
        
        embedding = self.model.encode(text, normalize_embeddings=normalize)
        return embedding.tolist()
    
    def encode_batch(self, 
                     texts: List[str], 
                     normalize: bool = True,
                     batch_size: int = 32,
                     show_progress: bool = False) -> List[List[float]]:
        """
        批量编码
        
        Args:
            texts: 文本列表
            normalize: 是否归一化
            batch_size: 批处理大小
            show_progress: 是否显示进度
            
        Returns:
            嵌入向量列表
        """
        if not texts:
            return []
        
        embeddings = self.model.encode(
            texts,
            normalize_embeddings=normalize,
            batch_size=batch_size,
            show_progress_bar=show_progress
        )
        
        return embeddings.tolist()
    
    def compute_similarity(self, 
                          text1: str, 
                          text2: str) -> float:
        """
        计算两个文本的相似度
        
        Args:
            text1: 文本1
            text2: 文本2
            
        Returns:
            余弦相似度 (-1 到 1)
        """
        embedding1 = self.encode(text1)
        embedding2 = self.encode(text2)
        
        # 计算余弦相似度
        vec1 = np.array(embedding1)
        vec2 = np.array(embedding2)
        
        similarity = np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2))
        
        return float(similarity)
    
    def find_most_similar(self, 
                         query: str, 
                         candidates: List[str],
                         top_k: int = 3) -> List[Tuple[str, float]]:
        """
        找出最相似的候选
        
        Args:
            query: 查询文本
            candidates: 候选文本列表
            top_k: 返回数量
            
        Returns:
            (文本, 相似度) 列表
        """
        query_embedding = self.encode(query)
        candidate_embeddings = self.encode_batch(candidates)
        
        # 计算相似度
        similarities = []
        for i, candidate_embedding in enumerate(candidate_embeddings):
            vec1 = np.array(query_embedding)
            vec2 = np.array(candidate_embedding)
            sim = np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2))
            similarities.append((candidates[i], float(sim)))
        
        # 排序
        similarities.sort(key=lambda x: x[1], reverse=True)
        
        return similarities[:top_k]
    
    def get_model_info(self) -> dict:
        """
        获取模型信息
        
        Returns:
            模型信息字典
        """
        return {
            "model_name": self.model_name,
            "language": self.language,
            "dimension": self.dimension,
            "max_seq_length": self.model.max_seq_length
        }
