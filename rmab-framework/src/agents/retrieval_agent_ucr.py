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
from config import config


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
        # 检索计数器，用于定期同步检查
        self._retrieve_count = 0
        self._check_interval = 10  # 每10次检索检查一次索引
        # 使用配置的统一路径
        try:
            # 使用配置获取数据库路径（自动检测已有数据的路径）
            db_path = config.get_chroma_db_path()
            print(f"[RetrievalAgent] 使用数据库路径: {db_path}")

            # 确保所有目录存在
            config.ensure_dirs()

            # 创建 VectorStore
            vector_store = VectorStore(persist_dir=db_path)

            # 创建 HybridRetriever，使用配置的BM25索引路径
            self.retriever = HybridRetriever(
                vector_store=vector_store,
                persist_dir=config.BM25_INDEX_DIR
            )

            final_count = self.retriever.vector_store.count()
            print(f"[RetrievalAgent] 数据库文档数: {final_count}")

            # 检查BM25索引状态，如果没有但有向量数据，则自动重建
            if self.retriever.bm25 is None and final_count > 0:
                print(f"[RetrievalAgent] BM25索引未找到，正在从{final_count}个文档重建...")
                success = self._rebuild_bm25_index()
                if success:
                    print(f"[RetrievalAgent] BM25索引重建完成，现在可以使用混合检索")
                else:
                    print(f"[RetrievalAgent] 警告: BM25索引重建失败")
            elif self.retriever.bm25 is None:
                print(f"[RetrievalAgent] 提示: 向量和BM25索引均为空，请先构建知识库")
            else:
                print(f"[RetrievalAgent] BM25索引已加载 ({len(self.retriever.corpus)}个文档)")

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
        
        # 1. 定期检查和同步BM25索引
        self._retrieve_count += 1
        if self._retrieve_count % self._check_interval == 0:
            self._rebuild_bm25_index_if_needed()

        # 2. 提取检索关键词
        keywords = self._extract_keywords(query)
        self.log(f"检索关键词: {keywords}")
        
        if not keywords:
            self.log("警告: 没有提取到任何关键词", "warning")
        
        context.metadata["keywords"] = keywords
        
        # 2. 使用混合检索（向量 + BM25）
        # 策略：使用原始查询 + 关键词组合进行检索，而不是逐个关键词检索
        retrieved_docs = []

        # 2.1 首先使用完整查询进行检索（最相关）
        try:
            self.log(f"使用完整查询进行检索: '{query}'...")
            docs = self.retriever.hybrid_search(
                query=query,
                top_k=top_k * 2,  # 获取更多结果供后续过滤
                dense_weight=0.6,  # 增加稠密检索权重，更好理解语义
                sparse_weight=0.4
            )
            self.log(f"完整查询检索到 {len(docs)} 条结果")
            retrieved_docs.extend(docs)
        except Exception as e:
            self.log(f"完整查询检索失败: {e}", "error")

        # 2.2 如果关键词和查询不同，再用关键词补充检索
        keyword_query = " ".join(keywords)
        if keyword_query and keyword_query.lower() != query.lower():
            try:
                self.log(f"使用关键词组合检索: '{keyword_query}'...")
                docs = self.retriever.hybrid_search(
                    query=keyword_query,
                    top_k=top_k,
                    dense_weight=0.5,
                    sparse_weight=0.5  # 关键词检索时增加BM25权重
                )
                self.log(f"关键词检索到 {len(docs)} 条结果")
                retrieved_docs.extend(docs)
            except Exception as e:
                self.log(f"关键词检索失败: {e}", "warning")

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
    
    def _build_bm25_index_only(self, documents: List[Dict]):
        """
        仅构建BM25索引（不添加到向量数据库）

        Args:
            documents: 文档列表
        """
        from rank_bm25 import BM25Okapi
        import re

        # 更新BM25索引
        self.retriever.corpus = [doc["content"] for doc in documents]
        self.retriever.doc_ids = [doc["id"] for doc in documents]

        # 分词
        def tokenize(text: str) -> List[str]:
            tokens = re.findall(r'[\u4e00-\u9fa5]+|[a-zA-Z]+|\d+', text.lower())
            return tokens

        tokenized_corpus = [tokenize(doc) for doc in self.retriever.corpus]
        self.retriever.bm25 = BM25Okapi(tokenized_corpus)

        # 保存到磁盘
        self.retriever._save_bm25_index()

    def rebuild_bm25_index(self) -> bool:
        """
        手动重建BM25索引（公共接口）

        Returns:
            是否成功重建
        """
        try:
            vector_count = self.retriever.vector_store.count()
            if vector_count == 0:
                print(f"[RetrievalAgent] 向量数据库为空，无法重建BM25索引")
                return False

            print(f"[RetrievalAgent] 手动重建BM25索引（{vector_count}个文档）...")
            self._rebuild_bm25_index(force=True)
            return True
        except Exception as e:
            print(f"[RetrievalAgent] 手动重建BM25索引失败: {e}")
            return False

    def _rebuild_bm25_index_if_needed(self):
        """
        检查并在必要时重建BM25索引（静默检查，不输出过多信息）
        """
        try:
            vector_count = self.retriever.vector_store.count()
            if vector_count == 0:
                return

            if self.retriever.bm25 is None:
                print(f"[RetrievalAgent] 自动重建BM25索引...")
                self._rebuild_bm25_index()
            else:
                bm25_count = len(self.retriever.corpus)
                if bm25_count != vector_count:
                    print(f"[RetrievalAgent] BM25索引不同步 ({bm25_count} vs {vector_count})，自动重建...")
                    self._rebuild_bm25_index(force=True)
        except Exception as e:
            print(f"[RetrievalAgent] 检查BM25索引状态时出错: {e}")

    def _rebuild_bm25_index(self, force: bool = False) -> bool:
        """
        从向量数据库重建BM25索引

        Args:
            force: 是否强制重建，即使索引看起来有效

        Returns:
            是否成功重建
        """
        try:
            # 检查是否需要重建
            vector_count = self.retriever.vector_store.count()

            if not force and self.retriever.bm25 is not None:
                bm25_count = len(self.retriever.corpus)
                if bm25_count == vector_count:
                    print(f"[RetrievalAgent] BM25索引已是最新 ({bm25_count}个文档)")
                    return True
                else:
                    print(f"[RetrievalAgent] BM25索引过期 ({bm25_count}) vs 向量库 ({vector_count})，需要重建")

            # 获取所有文档
            all_docs = []
            collection = self.retriever.vector_store.collection

            # 使用get方法获取所有文档
            result = collection.get()

            if result and result['ids']:
                for i, doc_id in enumerate(result['ids']):
                    # 简化metadata，移除嵌套结构（ChromaDB不支持嵌套字典）
                    raw_metadata = result['metadatas'][i] if result['metadatas'] else {}
                    # 只保留简单类型的metadata
                    simplified_metadata = {}
                    for key, value in raw_metadata.items():
                        if isinstance(value, (str, int, float, bool, list)):
                            simplified_metadata[key] = value
                        elif isinstance(value, dict):
                            # 将嵌套字典转换为JSON字符串
                            import json
                            simplified_metadata[key] = json.dumps(value, ensure_ascii=False)

                    doc = {
                        'id': doc_id,
                        'content': result['documents'][i] if result['documents'] else '',
                        'metadata': simplified_metadata
                    }
                    all_docs.append(doc)

            if all_docs:
                # 重建BM25索引 - 注意：BM25不需要embedding，只需要content
                # 调用build_index的简化版本
                self._build_bm25_index_only(all_docs)
                print(f"[RetrievalAgent] BM25索引重建完成: {len(all_docs)}个文档")
                return True
            else:
                print(f"[RetrievalAgent] 警告: 无法获取文档内容重建BM25索引")
                return False

        except Exception as e:
            print(f"[RetrievalAgent] BM25索引重建失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def retrieve(self, query: str, keywords: List[str] = None, top_k: int = 5) -> List[Dict]:
        """
        检索相关协议（简化接口）

        Args:
            query: 查询字符串
            keywords: 关键词列表（可选）
            top_k: 返回结果数量

        Returns:
            检索到的协议列表
        """
        self.log(f"检索: {query}")

        # 首次调用或定期检查和同步BM25索引
        self._retrieve_count += 1
        if self._retrieve_count == 1 or self._retrieve_count % self._check_interval == 0:
            self._rebuild_bm25_index_if_needed()

        # 如果BM25索引仍然不可用，输出警告
        if self.retriever.bm25 is None:
            print(f"[RetrievalAgent] 警告: BM25索引不可用，将仅使用向量检索")

        # 如果没有提供关键词，自动提取
        if not keywords:
            keywords = self._extract_keywords(query)

        # 使用改进的检索策略
        all_docs = []

        # 1. 使用完整查询进行检索
        try:
            docs = self.retriever.hybrid_search(
                query=query,
                top_k=top_k * 2,
                dense_weight=0.6,
                sparse_weight=0.4
            )
            all_docs.extend(docs)
        except Exception as e:
            self.log(f"查询检索失败: {e}", "warning")

        # 2. 使用关键词组合补充检索
        keyword_query = " ".join(keywords[:5])  # 使用前5个关键词
        if keyword_query and keyword_query.lower() != query.lower():
            try:
                docs = self.retriever.hybrid_search(
                    query=keyword_query,
                    top_k=top_k,
                    dense_weight=0.5,
                    sparse_weight=0.5
                )
                all_docs.extend(docs)
            except Exception as e:
                self.log(f"关键词检索失败: {e}", "warning")

        # 去重和重排序
        unique_docs = self._deduplicate(all_docs)
        ranked_docs = self._rerank(unique_docs, query)

        # 转换为协议格式
        protocols = []
        for doc in ranked_docs[:top_k]:
            metadata = doc.get("metadata", {}) or {}
            protocols.append({
                "name": metadata.get("name", doc.get("id", "unknown")),
                "content": doc.get("content", ""),
                "type": metadata.get("type", "ucr_protocol"),
                "score": doc.get("fusion_score", 0)
            })

        self.log(f"检索完成: {len(protocols)} 个协议")
        return protocols
    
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
