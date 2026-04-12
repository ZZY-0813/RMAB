"""
混合检索器
稠密检索 + 稀疏检索 (BM25)
"""

from typing import List, Dict, Tuple, Optional
import numpy as np
import os
import pickle
import json
from rank_bm25 import BM25Okapi

from .vector_store import VectorStore
from .embedder import Embedder


class HybridRetriever:
    """
    混合检索器

    结合稠密检索 (向量相似度) 和稀疏检索 (BM25)
    使用倒数排名融合 (RRF) 合并结果
    """

    def __init__(self,
                 vector_store: Optional[VectorStore] = None,
                 embedder: Optional[Embedder] = None,
                 persist_dir: Optional[str] = None):
        """
        初始化混合检索器

        Args:
            vector_store: 向量存储实例
            embedder: 嵌入模型实例
            persist_dir: BM25索引持久化目录
        """
        self.vector_store = vector_store or VectorStore()
        self.embedder = embedder or Embedder()

        # BM25相关
        self.bm25: Optional[BM25Okapi] = None
        self.corpus: List[str] = []
        self.doc_ids: List[str] = []

        # 持久化目录
        if persist_dir is None:
            persist_dir = os.path.join(self.vector_store.persist_dir, 'bm25_index')
        self.persist_dir = persist_dir
        os.makedirs(self.persist_dir, exist_ok=True)

        self.logger = self._get_logger()

        # 尝试加载已有的BM25索引
        self._load_bm25_index()
    
    def _get_logger(self):
        """获取日志记录器"""
        import logging
        return logging.getLogger("RMAB.HybridRetriever")

    def _get_bm25_paths(self):
        """获取BM25索引文件路径"""
        return {
            'bm25': os.path.join(self.persist_dir, 'bm25_index.pkl'),
            'corpus': os.path.join(self.persist_dir, 'corpus.json'),
            'doc_ids': os.path.join(self.persist_dir, 'doc_ids.json')
        }

    def _save_bm25_index(self):
        """保存BM25索引到磁盘"""
        if self.bm25 is None:
            return

        try:
            paths = self._get_bm25_paths()

            # 保存BM25索引
            with open(paths['bm25'], 'wb') as f:
                pickle.dump(self.bm25, f)

            # 保存corpus和doc_ids
            with open(paths['corpus'], 'w', encoding='utf-8') as f:
                json.dump(self.corpus, f, ensure_ascii=False)

            with open(paths['doc_ids'], 'w', encoding='utf-8') as f:
                json.dump(self.doc_ids, f)

            self.logger.info(f"BM25索引已保存到: {self.persist_dir}")
        except Exception as e:
            self.logger.error(f"保存BM25索引失败: {e}")

    def _load_bm25_index(self) -> bool:
        """
        从磁盘加载BM25索引

        Returns:
            是否成功加载
        """
        paths = self._get_bm25_paths()

        # 检查所有文件是否存在
        if not all(os.path.exists(p) for p in paths.values()):
            self.logger.info("未找到已有的BM25索引，需要重新构建")
            return False

        try:
            # 加载BM25索引
            with open(paths['bm25'], 'rb') as f:
                self.bm25 = pickle.load(f)

            # 加载corpus和doc_ids
            with open(paths['corpus'], 'r', encoding='utf-8') as f:
                self.corpus = json.load(f)

            with open(paths['doc_ids'], 'r', encoding='utf-8') as f:
                self.doc_ids = json.load(f)

            self.logger.info(f"BM25索引已从 {self.persist_dir} 加载，包含 {len(self.corpus)} 个文档")
            return True
        except Exception as e:
            self.logger.error(f"加载BM25索引失败: {e}")
            return False

    def _clear_bm25_index(self):
        """清除BM25索引文件"""
        try:
            paths = self._get_bm25_paths()
            for path in paths.values():
                if os.path.exists(path):
                    os.remove(path)
            self.logger.info("BM25索引已清除")
        except Exception as e:
            self.logger.error(f"清除BM25索引失败: {e}")

    def check_index_valid(self, expected_count: int) -> bool:
        """
        检查当前索引是否有效

        Args:
            expected_count: 预期的文档数量

        Returns:
            索引是否有效且匹配
        """
        if self.bm25 is None or not self.corpus:
            return False

        return len(self.corpus) == expected_count and len(self.doc_ids) == expected_count

    def build_index(self, documents: List[Dict]):
        """
        构建索引
        
        Args:
            documents: 文档列表，每个文档应包含:
                - id: 唯一标识
                - content: 文本内容
                - 其他元数据
        """
        self.logger.info(f"Building index for {len(documents)} documents")
        
        # 1. 向量索引
        self.logger.info("Building vector index...")
        docs_with_embeddings = []
        
        for i, doc in enumerate(documents):
            if i % 100 == 0:
                self.logger.info(f"Encoding document {i}/{len(documents)}")
            
            try:
                embedding = self.embedder.encode(doc["content"])
                doc["embedding"] = embedding
                docs_with_embeddings.append(doc)
            except Exception as e:
                self.logger.error(f"Error encoding document {doc.get('id')}: {e}")
        
        self.vector_store.add_documents(docs_with_embeddings)
        
        # 2. BM25索引
        self.logger.info("Building BM25 index...")
        self.corpus = [doc["content"] for doc in documents]
        self.doc_ids = [doc["id"] for doc in documents]

        # 分词
        tokenized_corpus = [self._tokenize(doc) for doc in self.corpus]
        self.bm25 = BM25Okapi(tokenized_corpus)

        # 3. 保存BM25索引到磁盘
        self._save_bm25_index()

        self.logger.info("Index building completed")
    
    def _tokenize(self, text: str) -> List[str]:
        """
        分词
        
        Args:
            text: 输入文本
            
        Returns:
            分词结果
        """
        # 简单的空格分词，可以替换为更复杂的分词器
        import re
        # 保留中英文单词和数字
        tokens = re.findall(r'[\u4e00-\u9fa5]+|[a-zA-Z]+|\d+', text.lower())
        return tokens
    
    def hybrid_search(self,
                      query: str,
                      top_k: int = 5,
                      dense_weight: float = 0.5,
                      sparse_weight: float = 0.3,
                      doc_types: Optional[List[str]] = None) -> List[Dict]:
        """
        混合检索

        Args:
            query: 查询文本
            top_k: 返回结果数量
            dense_weight: 稠密检索权重
            sparse_weight: 稀疏检索权重
            doc_types: 按文档类型过滤（如 ['ucr_protocol', 'example']）

        Returns:
            检索结果列表
        """
        self.logger.info(f"Hybrid search for: {query[:50]}...")
        if doc_types:
            self.logger.info(f"Filtering by types: {doc_types}")

        # 1. 稠密检索
        try:
            query_embedding = self.embedder.encode(query)
            dense_results = self.vector_store.search(
                query_embedding,
                top_k=top_k*2,
                doc_types=doc_types
            )
            self.logger.info(f"Dense retrieval: {len(dense_results)} results")
        except Exception as e:
            self.logger.error(f"Dense retrieval error: {e}")
            dense_results = []
        
        # 2. 稀疏检索 (BM25)
        try:
            if self.bm25 is None:
                self.logger.warning("BM25 index not built, skipping sparse retrieval")
                sparse_results = []
            else:
                tokenized_query = self._tokenize(query)
                bm25_scores = self.bm25.get_scores(tokenized_query)
                
                # 获取Top-K
                top_indices = np.argsort(bm25_scores)[-top_k*2:][::-1]
                
                sparse_results = []
                for idx in top_indices:
                    if idx < len(self.corpus) and bm25_scores[idx] > 0:
                        sparse_results.append({
                            "id": self.doc_ids[idx],
                            "content": self.corpus[idx],
                            "score": float(bm25_scores[idx]),
                            "type": "sparse"
                        })
                
                self.logger.info(f"Sparse retrieval: {len(sparse_results)} results")
        except Exception as e:
            self.logger.error(f"Sparse retrieval error: {e}")
            sparse_results = []
        
        # 3. 融合排序
        fused_results = self._reciprocal_rank_fusion(
            dense_results, 
            sparse_results,
            dense_weight,
            sparse_weight
        )
        
        self.logger.info(f"Fusion: {len(fused_results)} results")
        
        return fused_results[:top_k]
    
    def _reciprocal_rank_fusion(self, 
                                 dense_results: List[Dict], 
                                 sparse_results: List[Dict],
                                 dense_weight: float,
                                 sparse_weight: float,
                                 k: int = 60) -> List[Dict]:
        """
        倒数排名融合 (Reciprocal Rank Fusion)
        
        RRF公式: score = Σ weight_i / (k + rank_i)
        
        Args:
            dense_results: 稠密检索结果
            sparse_results: 稀疏检索结果
            dense_weight: 稠密检索权重
            sparse_weight: 稀疏检索权重
            k: RRF常数
            
        Returns:
            融合后的结果
        """
        scores = {}
        doc_info = {}
        
        # 稠密检索得分
        for rank, doc in enumerate(dense_results):
            doc_id = doc.get("id")
            if doc_id:
                scores[doc_id] = scores.get(doc_id, 0) + dense_weight / (k + rank)
                doc_info[doc_id] = doc
        
        # 稀疏检索得分
        for rank, doc in enumerate(sparse_results):
            doc_id = doc.get("id")
            if doc_id:
                scores[doc_id] = scores.get(doc_id, 0) + sparse_weight / (k + rank)
                if doc_id not in doc_info:
                    doc_info[doc_id] = doc
        
        # 组装结果
        fused = []
        for doc_id, score in sorted(scores.items(), key=lambda x: x[1], reverse=True):
            doc = doc_info[doc_id].copy()
            doc["fusion_score"] = score
            fused.append(doc)
        
        return fused
    
    def dense_search(self, query: str, top_k: int = 5) -> List[Dict]:
        """
        仅稠密检索
        
        Args:
            query: 查询文本
            top_k: 返回结果数量
            
        Returns:
            检索结果
        """
        query_embedding = self.embedder.encode(query)
        return self.vector_store.search(query_embedding, top_k=top_k)
    
    def sparse_search(self, query: str, top_k: int = 5) -> List[Dict]:
        """
        仅稀疏检索
        
        Args:
            query: 查询文本
            top_k: 返回结果数量
            
        Returns:
            检索结果
        """
        if self.bm25 is None:
            return []
        
        tokenized_query = self._tokenize(query)
        bm25_scores = self.bm25.get_scores(tokenized_query)
        
        top_indices = np.argsort(bm25_scores)[-top_k:][::-1]
        
        results = []
        for idx in top_indices:
            if idx < len(self.corpus) and bm25_scores[idx] > 0:
                results.append({
                    "id": self.doc_ids[idx],
                    "content": self.corpus[idx],
                    "score": float(bm25_scores[idx]),
                    "type": "sparse"
                })
        
        return results
