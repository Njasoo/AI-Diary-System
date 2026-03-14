import requests
import json

url = "http://127.0.0.1:8000/api/diary/chat/"
# 问一个日记里才有的细节
data = {"query": "我送给小明的毕业礼物是什么样子的？"}

try:
    response = requests.post(url, json=data)
    result = response.json()
    print("\n=== 用户提问 ===")
    print(data["query"])
    print("\n=== AI 回答 ===")
    print(result.get("answer"))
    print("\n=== 检索依据 ===")
    for idx, m in enumerate(result.get("source_memories", [])):
        print(f"依据{idx+1}: {m['content']}")
except Exception as e:
    print("请求失败:", e)
