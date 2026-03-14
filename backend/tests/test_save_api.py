import requests
import json

url = "http://127.0.0.1:8000/api/diary/save/"
data = {
    "content": "下午又因为毕设进度焦虑了，习惯性地去买了个甜点吃。看来我的解压方式真的很依赖高糖分。"
}

try:
    response = requests.post(url, json=data)
    print("状态码:", response.status_code)
    print("返回结果:", json.dumps(response.json(), indent=4, ensure_ascii=False))
except Exception as e:
    print("请求失败:", e)
