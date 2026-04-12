"""
向量存储管理
基于ChromaDB实现
"""

import os
from typing import List, Dict, Optional, Union
import chromadb
from chromadb.config import Settings

from config import config


class VectorStore:
    """
    向量存储管理类
    
    功能:
    - 文档向量化存储
    - 相似度搜索
    - 持久化管理
    """
    
    def __init__(self,
                 collection_name: str = "biocode_kb",
                 persist_dir: str = None):
        """
        初始化向量存储

        Args:
            collection_name: 集合名称
            persist_dir: 持久化目录（默认使用配置）
        """
        # 使用配置的默认路径
        if persist_dir is None:
            persist_dir = config.get_chroma_db_path()

        self.persist_dir = persist_dir
        self.collection_name = collection_name

        # 确保目录存在
        os.makedirs(persist_dir, exist_ok=True)
        config.ensure_dirs()  # 确保所有配置目录都存在
        
        # 创建客户端（使用 PersistentClient 进行持久化）
        self.client = chromadb.PersistentClient(path=persist_dir)
        
        # 获取或创建集合
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}  # 使用余弦相似度
        )
        
        self.logger = self._get_logger()
    
    def _get_logger(self):
        """获取日志记录器"""
        import logging
        return logging.getLogger("RMAB.VectorStore")
    
    def add_documents(self, documents: List[Dict], batch_size: int = 100):
        """
        添加文档到向量存储
        
        Args:
            documents: 文档列表，每个文档应包含:
                - id: 唯一标识
                - content: 文本内容
                - embedding: 向量嵌入 (可选)
                - metadata: 元数据 (可选)
            batch_size: 批处理大小
        """
        total = len(documents)
        self.logger.info(f"Adding {total} documents to vector store")
        
        # 分批处理
        for i in range(0, total, batch_size):
            batch = documents[i:i+batch_size]
            
            ids = [doc["id"] for doc in batch]
            texts = [doc["content"] for doc in batch]
            embeddings = [doc.get("embedding") for doc in batch]
            
            # 提取元数据
            metadatas = []
            for doc in batch:
                meta = {k: v for k, v in doc.items() 
                       if k not in ["id", "content", "embedding"]}
                metadatas.append(meta)
            
            # 检查是否所有文档都有嵌入向量
            has_embeddings = all(e is not None for e in embeddings)
            
            try:
                if has_embeddings:
                    self.collection.add(
                        ids=ids,
                        documents=texts,
                        embeddings=embeddings,
                        metadatas=metadatas
                    )
                else:
                    self.collection.add(
                        ids=ids,
                        documents=texts,
                        metadatas=metadatas
                    )
                
                self.logger.info(f"Added batch {i//batch_size + 1}/{(total-1)//batch_size + 1}")
                
            except Exception as e:
                self.logger.error(f"Error adding batch: {e}")
                raise
    
    def search(self,
               query_embedding: List[float],
               top_k: int = 5,
               filter_dict: Optional[Dict] = None,
               doc_types: Optional[List[str]] = None) -> List[Dict]:
        """
        向量相似度搜索

        Args:
            query_embedding: 查询向量
            top_k: 返回结果数量
            filter_dict: 过滤条件（ChromaDB where 子句）
            doc_types: 按文档类型过滤（如 ['ucr_protocol', 'example']）

        Returns:
            搜索结果列表
        """
        try:
            # 构建过滤条件
            where_clause = filter_dict

            # 如果指定了文档类型，添加到过滤条件
            if doc_types:
                type_filter = {"type": {"$in": doc_types}}
                if where_clause:
                    # 合并现有条件
                    where_clause = {"$and": [where_clause, type_filter]}
                else:
                    where_clause = type_filter

            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                where=where_clause
            )
            
            documents = []
            for i in range(len(results["ids"][0])):
                doc = {
                    "id": results["ids"][0][i],
                    "content": results["documents"][0][i],
                    "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                    "distance": results["distances"][0][i] if results["distances"] else 0
                }
                documents.append(doc)
            
            return documents
            
        except Exception as e:
            self.logger.error(f"Error in search: {e}")
            return []
    
    def search_by_text(self, 
                       query_text: str, 
                       top_k: int = 5) -> List[Dict]:
        """
        基于文本的搜索 (需要集合已配置嵌入函数)
        
        Args:
            query_text: 查询文本
            top_k: 返回结果数量
            
        Returns:
            搜索结果列表
        """
        try:
            results = self.collection.query(
                query_texts=[query_text],
                n_results=top_k
            )
            
            documents = []
            for i in range(len(results["ids"][0])):
                doc = {
                    "id": results["ids"][0][i],
                    "content": results["documents"][0][i],
                    "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                    "distance": results["distances"][0][i] if results["distances"] else 0
                }
                documents.append(doc)
            
            return documents
            
        except Exception as e:
            self.logger.error(f"Error in text search: {e}")
            return []
    
    def get_document(self, doc_id: str) -> Optional[Dict]:
        """
        根据ID获取文档
        
        Args:
            doc_id: 文档ID
            
        Returns:
            文档或None
        """
        try:
            result = self.collection.get(ids=[doc_id])
            
            if result["ids"]:
                return {
                    "id": result["ids"][0],
                    "content": result["documents"][0],
                    "metadata": result["metadatas"][0] if result["metadatas"] else {}
                }
            return None
            
        except Exception as e:
            self.logger.error(f"Error getting document: {e}")
            return None
    
    def delete_documents(self, doc_ids: List[str]):
        """
        删除文档
        
        Args:
            doc_ids: 文档ID列表
        """
        try:
            self.collection.delete(ids=doc_ids)
            self.logger.info(f"Deleted {len(doc_ids)} documents")
        except Exception as e:
            self.logger.error(f"Error deleting documents: {e}")
            raise
    
    def update_document(self, doc_id: str, document: Dict):
        """
        更新文档
        
        Args:
            doc_id: 文档ID
            document: 新文档内容
        """
        try:
            # 先删除旧文档
            self.delete_documents([doc_id])
            
            # 添加新文档
            document["id"] = doc_id
            self.add_documents([document])
            
            self.logger.info(f"Updated document {doc_id}")
            
        except Exception as e:
            self.logger.error(f"Error updating document: {e}")
            raise
    
    def count(self) -> int:
        """
        获取文档总数
        
        Returns:
            文档数量
        """
        try:
            return self.collection.count()
        except Exception as e:
            self.logger.error(f"Error counting documents: {e}")
            return 0
    
    def persist(self):
        """
        持久化存储
        注：新版 ChromaDB 使用 PersistentClient 时自动持久化，无需手动调用
        """
        try:
            # 新版 ChromaDB 自动持久化
            self.logger.info(f"Vector store persisted to {self.persist_dir}")
        except Exception as e:
            self.logger.error(f"Error persisting: {e}")
            raise
    
    def clear(self):
        """
        清空集合
        """
        try:
            # 删除并重新创建集合
            self.client.delete_collection(self.collection_name)
            self.collection = self.client.create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"}
            )
            self.logger.info(f"Collection {self.collection_name} cleared")
        except Exception as e:
            self.logger.error(f"Error clearing collection: {e}")
            raise
