import chromadb

# 路径根据你的实际目录调整
path = "../chroma_db"
client = chromadb.PersistentClient(path=path)
collection = client.get_collection(name="user_diary_memory")

# 1. 查总数（看看用户 B 到底存了几条）
print(f"当前总条数: {collection.count()}")

# 2. 搜索关键词
results = collection.get(where_document={"$contains": "抽屉"})
print(f"包含'抽屉'的记录数: {len(results['ids'])}")
if len(results["ids"]) > 0:
    print("找到内容:", results["documents"][0])
