"""
知识检索Agent (UCR版本 - ChromaDB版)

使用向量数据库(ChromaDB)进行混合检索(稠密+稀疏)
"""

from typing import List, Dict, Optional
import os
import json
import sys
import traceback

# 添加 src 到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from agents.base_agent import BaseAgent, AgentContext
from rag.retriever import HybridRetriever
from rag.vector_store import VectorStore


class RetrievalAgent(BaseAgent):
    """
    知识检索Agent - UCR版本
    
    基于ChromaDB的混合检索:
    1. 稠密检索 (向量相似度)
    2. 稀疏检索 (BM25)
    3. RRF融合排序
    """
    
    def __init__(self, llm_model: str = "gpt-4"):
        super().__init__("RetrievalAgent", llm_model)
        # 使用绝对路径确保数据库连接正确
        try:
            # 检查多个可能的数据库位置（优先使用存在且有数据的）
            possible_paths = [
                # 方案1: 当前工作目录下的 chroma_db
                os.path.join(os.getcwd(), 'chroma_db'),
                # 方案2: 脚本所在目录的父目录下的 chroma_db（即 src/../chroma_db）
                os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'chroma_db'),
                # 方案3: 脚本所在目录下的 chroma_db
                os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src', 'chroma_db'),
            ]
            
            db_path = None
            for path in possible_paths:
                print(f"[RetrievalAgent] 检查路径: {path}")
                if os.path.exists(path):
                    try:
                        vs = VectorStore(persist_dir=path)
                        count = vs.count()
                        print(f"[RetrievalAgent]   -> 存在，{count} 个文档")
                        if count > 0:
                            db_path = path
                            print(f"[RetrievalAgent]   -> 使用此路径")
                            break
                    except Exception as e:
                        print(f"[RetrievalAgent]   -> 读取失败: {e}")
            
            if db_path is None:
                # 默认使用第一个路径
                db_path = possible_paths[0]
                print(f"[RetrievalAgent] 警告: 未找到有数据的数据库，使用默认路径: {db_path}")
            
            # 创建 VectorStore
            vector_store = VectorStore(persist_dir=db_path)
            self.retriever = HybridRetriever(vector_store=vector_store)
            
            final_count = self.retriever.vector_store.count()
            print(f"[RetrievalAgent] 最终数据库: {db_path}")
            print(f"[RetrievalAgent] 最终文档数: {final_count}")
        except Exception as e:
            print(f"[RetrievalAgent] 初始化失败: {e}")
            import traceback
            traceback.print_exc()
            raise
        
    def execute(self, context: AgentContext) -> AgentContext:
        """
        执行知识检索
        
        Args:
            context: 包含查询的上下文
            
        Returns:
            包含检索结果的更新上下文
        """
        self.log("开始检索相关知识...")
        
        query = context.query
        self.log(f"查询: {query}")
        
        # 调试：检查数据库连接
        try:
            import os
            persist_dir = self.retriever.vector_store.persist_dir
            abs_path = os.path.abspath(persist_dir)
            db_count = self.retriever.vector_store.count()
            
            # 强制打印到 stdout
            print(f"[RetrievalAgent DEBUG] 当前工作目录: {os.getcwd()}")
            print(f"[RetrievalAgent DEBUG] 数据库路径: {persist_dir}")
            print(f"[RetrievalAgent DEBUG] 绝对路径: {abs_path}")
            print(f"[RetrievalAgent DEBUG] 数据库文档数: {db_count}")
            print(f"[RetrievalAgent DEBUG] 目录是否存在: {os.path.exists(persist_dir)}")
            
            # 如果数据库为空，尝试重新连接
            if db_count == 0:
                print(f"[RetrievalAgent DEBUG] 警告: 数据库为空，尝试使用绝对路径重连...")
                from rag.vector_store import VectorStore
                abs_db_path = os.path.join(os.path.dirname(__file__), '..', '..', 'chroma_db')
                self.retriever.vector_store = VectorStore(persist_dir=abs_db_path)
                new_count = self.retriever.vector_store.count()
                print(f"[RetrievalAgent DEBUG] 重连后文档数: {new_count}")
            
        except Exception as e:
            print(f"[RetrievalAgent DEBUG] 数据库连接错误: {e}")
            import traceback
            print(traceback.format_exc())
        
        # 1. 提取检索关键词
        keywords = self._extract_keywords(query)
        self.log(f"检索关键词: {keywords}")
        
        if not keywords:
            self.log("警告: 没有提取到任何关键词", "warning")
        
        context.metadata["keywords"] = keywords
        
        # 2. 使用混合检索（向量 + BM25）
        retrieved_docs = []
        for keyword in keywords:
            try:
                self.log(f"正在检索关键词: '{keyword}'...")
                docs = self.retriever.hybrid_search(
                    query=keyword,
                    top_k=5,
                    dense_weight=0.5,
                    sparse_weight=0.3
                )
                self.log(f"关键词 '{keyword}' 检索到 {len(docs)} 条结果")
                
                # 显示前几个结果
                for i, doc in enumerate(docs[:3]):
                    doc_id = doc.get('id', 'unknown')
                    self.log(f"  - 结果 {i+1}: {doc_id}")
                
                retrieved_docs.extend(docs)
            except Exception as e:
                self.log(f"关键词 '{keyword}' 检索失败: {e}", "error")
                traceback.print_exc()
        
        self.log(f"总共检索到 {len(retrieved_docs)} 条原始结果")
        
        # 3. 去重和重排序
        try:
            unique_docs = self._deduplicate(retrieved_docs)
            self.log(f"去重后: {len(unique_docs)} 条")
            
            ranked_docs = self._rerank(unique_docs, query)
            self.log(f"重排序后: {len(ranked_docs)} 条")
        except Exception as e:
            self.log(f"去重/重排序失败: {e}", "error")
            traceback.print_exc()
            ranked_docs = retrieved_docs  # 失败时直接使用原始结果
        
        # 4. 组装知识包（按类型分类）
        # 注：type 字段在 metadata 中
        def get_doc_type(doc):
            return doc.get("metadata", {}).get("type") if doc.get("metadata") else doc.get("type")
        
        try:
            knowledge_package = {
                "primitives": [doc for doc in ranked_docs if get_doc_type(doc) == "primitive"],
                "examples": [doc for doc in ranked_docs if get_doc_type(doc) == "example"],
                "constraints": [doc for doc in ranked_docs if get_doc_type(doc) == "constraint"],
                "ucr_protocols": [doc for doc in ranked_docs if get_doc_type(doc) == "ucr_protocol"],
                "total_docs": len(ranked_docs),
                "keywords": keywords
            }
            
            self.log(f"知识包组装完成: {len(knowledge_package['primitives'])} 原语, "
                    f"{len(knowledge_package['examples'])} 示例, "
                    f"{len(knowledge_package['ucr_protocols'])} UCR协议")
            
            context.knowledge = knowledge_package
            
        except Exception as e:
            self.log(f"组装知识包失败: {e}", "error")
            traceback.print_exc()
            # 返回空知识包
            context.knowledge = {
                "primitives": [],
                "examples": [],
                "constraints": [],
                "ucr_protocols": [],
                "total_docs": 0,
                "keywords": keywords
            }
        
        return context
    
    def _extract_keywords(self, query: str) -> List[str]:
        """
        从查询中提取检索关键词
        
        Args:
            query: 用户查询
            
        Returns:
            关键词列表
        """
        keywords = []
        
        # 操作关键词
        op_keywords = {
            "混合": "MIX",
            "mix": "MIX",
            "稀释": "DILUTE",
            "dilute": "DILUTE",
            "分裂": "SPLIT",
            "split": "SPLIT",
            "检测": "DETECT",
            "detect": "DETECT",
            "sense": "DETECT",
            "PCR": "PCR",
            "pcr": "PCR",
            "蛋白质": "Protein",
            "protein": "Protein",
            "血浆": "Plasma",
            "plasma": "Plasma",
            "葡萄糖": "Glucose",
            "glucose": "Glucose",
            "乳酸": "Lactate",
            "lactate": "Lactate",
            "加热": "heat",
            "heat": "heat",
            "冷却": "cool",
            "cool": "cool",
            "移动": "move",
            "move": "move",
            "创建": "create",
            "create": "create",
            # 试剂名称
            "tris-hcl": "tris-hcl",
            "tris": "tris-hcl",
            "kcl": "kcl",
            "bovine": "bovine",
            "gelatin": "gelatin",
            "primer": "primer",
            "amplitag": "amplitag",
            "lambda": "lambda",
            "beosynucleotide": "beosynucleotide",
            # 其他
            "扩增": "PCR",
            "放大": "PCR",
            "dispense": "DISPENSE",
            "output": "OUTPUT",
        }
        
        query_lower = query.lower()
        for keyword, mapped in op_keywords.items():
            if keyword in query_lower:
                keywords.append(mapped)
        
        return list(set(keywords))
    
    def _deduplicate(self, docs: List[Dict]) -> List[Dict]:
        """
        去重
        
        Args:
            docs: 文档列表
            
        Returns:
            去重后的文档列表
        """
        seen = set()
        unique = []
        
        for doc in docs:
            # 使用ID或内容前50字符作为唯一标识
            doc_id = doc.get("id")
            if not doc_id:
                content = doc.get("content", "")
                doc_id = content[:50]
            
            if doc_id not in seen:
                seen.add(doc_id)
                unique.append(doc)
        
        return unique
    
    def _rerank(self, docs: List[Dict], query: str) -> List[Dict]:
        """
        重排序文档
        
        Args:
            docs: 文档列表
            query: 原始查询
            
        Returns:
            重排序后的文档列表
        """
        # 计算每个文档的相关性分数
        scored_docs = []
        
        for doc in docs:
            score = self._calculate_relevance(doc, query)
            scored_docs.append((doc, score))
        
        # 按分数降序排序
        scored_docs.sort(key=lambda x: x[1], reverse=True)
        
        # 返回Top-10
        return [doc for doc, _ in scored_docs[:10]]
    
    def _calculate_relevance(self, doc: Dict, query: str) -> float:
        """
        计算文档与查询的相关性分数
        
        Args:
            doc: 文档
            query: 查询
            
        Returns:
            相关性分数
        """
        score = 0.0
        content = doc.get("content", "").lower()
        
        # 从 metadata 或顶层获取字段
        metadata = doc.get("metadata", {}) or {}
        name = metadata.get("name", doc.get("name", "")).lower()
        doc_type = metadata.get("type", doc.get("type", ""))
        
        query_lower = query.lower()
        query_words = set(query_lower.split())
        
        # 1. 关键词匹配
        content_words = set(content.split())
        overlap = query_words & content_words
        score += len(overlap) / len(query_words) * 0.4 if query_words else 0
        
        # 2. 名称匹配
        for word in query_words:
            if word in name:
                score += 0.3
                break
        
        # 3. 类型加分
        type_weights = {
            "example": 0.2,       # 示例很有价值
            "primitive": 0.15,    # 原语定义
            "constraint": 0.1,    # 约束规则
            "ucr_protocol": 0.25  # UCR协议（高价值）
        }
        score += type_weights.get(doc_type, 0)
        
        # 4. 融合分数
        fusion_score = doc.get("fusion_score", 0)
        score += fusion_score * 0.1
        
        return score
