import requests
import json

url = "http://127.0.0.1:8000/api/diary/insight/"

try:
    response = requests.get(url)
    result = response.json()
    print("\n===== 智能行为画像洞察报告 =====")
    report = result.get("persona_report")
    print(f"【行为模式】: {report.get('behavior_patterns')}")
    print(f"【思维习惯】: {report.get('thinking_habits')}")
    print(f"【应激反应】: {report.get('stress_response')}")
    print(f"【AI 的建议】: \n{report.get('suggestion')}")
except Exception as e:
    print("洞察生成失败:", e)
