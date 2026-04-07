"""
知识检索Agent
RAG检索增强
"""

from typing import List, Dict, Tuple, Optional
import numpy as np

from .base_agent import BaseAgent, AgentContext
from ..rag.retriever import HybridRetriever


class RetrievalAgent(BaseAgent):
    """
    知识检索Agent
    
    职责:
    1. 从ODG提取检索关键词
    2. 执行混合检索 (稠密+稀疏)
    3. 去重和重排序
    4. 组装增强知识包
    """
    
    def __init__(self, llm_model: str = "gpt-4"):
        super().__init__("RetrievalAgent", llm_model)
        self.retriever = HybridRetriever()
        
    def execute(self, context: AgentContext) -> AgentContext:
        """
        执行知识检索
        
        Args:
            context: 包含ODG的上下文
            
        Returns:
            包含知识包的更新上下文
        """
        if not context.odg:
            self.log("ODG为空，跳过知识检索", "warning")
            context.knowledge = {"primitives": [], "examples": [], "constraints": []}
            return context
        
        self.log("开始检索相关知识...")
        
        # 1. 从ODG提取检索关键词
        keywords = self._extract_keywords(context.odg)
        self.log(f"检索关键词: {keywords}")
        context.metadata["keywords"] = keywords
        
        # 2. 混合检索
        retrieved_docs = []
        for keyword in keywords:
            try:
                docs = self.retriever.hybrid_search(
                    query=keyword,
                    top_k=5,
                    dense_weight=0.5,
                    sparse_weight=0.3
                )
                retrieved_docs.extend(docs)
                self.log(f"关键词 '{keyword}' 检索到 {len(docs)} 条结果")
            except Exception as e:
                self.log_error(e, f"hybrid search for '{keyword}'")
        
        # 3. 去重和重排序
        unique_docs = self._deduplicate(retrieved_docs)
        ranked_docs = self._rerank(unique_docs, context.query)
        
        # 4. 组装知识包
        knowledge_package = {
            "primitives": [doc for doc in ranked_docs if doc.get("type") == "primitive"],
            "examples": [doc for doc in ranked_docs if doc.get("type") == "example"],
            "constraints": [doc for doc in ranked_docs if doc.get("type") == "constraint"],
            "total_docs": len(ranked_docs),
            "keywords": keywords
        }
        
        context.knowledge = knowledge_package
        self.log(f"知识包组装完成: {len(knowledge_package['primitives'])} 原语, "
                f"{len(knowledge_package['examples'])} 示例")
        
        return context
    
    def _extract_keywords(self, odg) -> List[str]:
        """
        从ODG提取检索关键词
        
        Args:
            odg: 操作依赖图
            
        Returns:
            关键词列表
        """
        keywords = set()
        
        # 提取操作类型
        for op in odg.operations:
            keywords.add(op.type)
            # 添加同义词
            synonyms = self._get_synonyms(op.type)
            keywords.update(synonyms)
        
        # 提取参数类型
        for op in odg.operations:
            for param_name in op.params.keys():
                keywords.add(param_name)
        
        # 提取约束类型
        for constraint in odg.constraints:
            keywords.add(constraint.type)
        
        return list(keywords)
    
    def _get_synonyms(self, operation_type: str) -> List[str]:
        """
        获取操作类型的同义词
        
        Args:
            operation_type: 操作类型
            
        Returns:
            同义词列表
        """
        synonym_map = {
            "heat": ["加热", "升温", "thermal"],
            "cool": ["冷却", "降温", "制冷"],
            "mix": ["混合", "搅拌", "blend"],
            "merge": ["合并", "融合", "combine"],
            "split": ["分裂", "分割", "divide"],
            "move": ["移动", "转移", "transport"],
            "sense": ["检测", "测量", "detect", "measure"],
            "image": ["成像", "拍照", "capture"],
            "create": ["创建", "生成", "generate"],
            "PCR": ["扩增", "amplification", "polymerase"],
            "loop": ["循环", "重复", "iterate"]
        }
        return synonym_map.get(operation_type.lower(), [])
    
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
        name = doc.get("name", "").lower()
        doc_type = doc.get("type", "")
        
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
            "example": 0.2,  # 示例很有价值
            "primitive": 0.15,  # 原语定义
            "constraint": 0.1   # 约束规则
        }
        score += type_weights.get(doc_type, 0)
        
        # 4. 融合分数
        fusion_score = doc.get("fusion_score", 0)
        score += fusion_score * 0.1
        
        return score
