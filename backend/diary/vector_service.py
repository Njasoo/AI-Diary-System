import chromadb
import os
from django.conf import settings

# 导入专门的向量函数库
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

CHROMA_DATA_PATH = os.path.join(settings.BASE_DIR, "chroma_db")


class VectorStore:
    def __init__(self):
        if not os.path.exists(CHROMA_DATA_PATH):
            os.makedirs(CHROMA_DATA_PATH)

        self.client = chromadb.PersistentClient(path=CHROMA_DATA_PATH)

        # 使用 SentenceTransformer 加载模型
        # 该模型会自动从 hf-mirror.com 下载，约 400MB，只需下载一次
        self.emb_fn = SentenceTransformerEmbeddingFunction(
            model_name="paraphrase-multilingual-MiniLM-L12-v2"
        )

        self.collection = self.client.get_or_create_collection(
            name="user_diary_memory", embedding_function=self.emb_fn
        )

    def add_memory(self, diary_id, user_id, text, metadata):
        # 存入时强制加上 user_id
        metadata["user_id"] = str(user_id)
        # 这里参数是数组是为了方便批量添加
        self.collection.add(documents=[text], metadatas=[metadata], ids=[str(diary_id)])

    def delete_memory(self, diary_id):
        self.collection.delete(ids=[str(diary_id)])

    def update_memory(self, diary_id, text, metadata):
        """同步更新向量库中的数据"""
        try:
            # upsert 如果 ID 存在则更新，不存在则新增
            self.collection.upsert(
                documents=[text], metadatas=[metadata], ids=[str(diary_id)]
            )
            print(f"向量库已同步更新 ID: {diary_id}")
        except Exception as e:
            print(f"向量库更新失败: {e}")

    def query_memory(self, user_id, query_text, n_results=5):
        # 查询时使用 where 过滤条件，只找当前用户的
        return self.collection.query(
            query_texts=[query_text],
            n_results=n_results,
            where={"user_id": str(user_id)},
        )


vector_db = VectorStore()
