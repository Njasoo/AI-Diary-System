import json
import re
from langchain_openai import ChatOpenAI
from django.conf import settings


class AIService:
    def __init__(self):
        # 切换到硅基流动后端
        self.llm = ChatOpenAI(
            model=settings.AI_MODEL_NAME,
            openai_api_key=settings.SILICONFLOW_API_KEY,
            openai_api_base="https://api.siliconflow.cn/v1",
            max_tokens=1024,
            temperature=0.7,
        )

    def analyze_diary(self, content):
        # ... (之前的 system_prompt 逻辑保持不变)
        system_prompt = """
        你是一个专业的心理咨询师和行为分析专家。请分析用户的日记，并以严格的 JSON 格式返回结果。
        
        【重要约束】：
        1. 必须且只能输出 JSON 块，不要包含任何解释性文字。
        2. JSON 内部所有字段的“值”（Value）必须使用【简体中文】。
        
        JSON 必须包含以下字段：
        1. sentiment_score: -1.0 到 1.0 之间的浮点数，代表情绪极性。
        2. behavior_tags: 字符串数组，提取具体行为标签（必须用中文）。
        3. thinking_pattern: 字符串，简短描述用户的思维模式（必须用中文）。
        4. aesthetic_preference: 字符串，描述用户的审美或艺术喜好（必须用中文）。
        5. summary: 字符串，50字以内的日记内容总结（必须用中文）。
        6. synthetic_queries: 字符串数组，生成3个用户未来可能会提问的问题（必须用中文）。
        """

        try:
            response = self.llm.invoke([("system", system_prompt), ("human", content)])

            raw_text = response.content.strip()
            # 硅基流动返回 V3 模型非常标准，通常不需要复杂的正则，但保留正则更稳
            clean_text = re.sub(
                r"<think>.*?</think>", "", raw_text, flags=re.DOTALL
            ).strip()
            json_match = re.search(r"\{.*\}", clean_text, re.DOTALL)

            if json_match:
                return json.loads(json_match.group())
            return None
        except Exception as e:
            print(f"硅基流动 API 调用失败: {e}")
            return None

    def chat_with_memory(self, query, context_docs):
        """第三阶段核心：利用检索到的记忆进行对话"""

        # 构造背景资料字符串
        context_str = ""
        for i, doc in enumerate(context_docs):
            context_str += f"\n记忆片段{i+1} (日期: {doc['metadata'].get('date')}): {doc['content']}\n"

        system_prompt = f"""
        你是一个拥有超强洞察力的智能日记助手。你不仅记得用户写下的每一件事，还能通过细节推断用户的喜好。
        
        以下是从用户历史日记中检索出的【绝对真实】的记忆片段：
        {context_str}
        
        【回复指令】：
        1. 深度检索：即使日记里没有直接说“我喜欢XX”，但如果提到了“吃了XX心情变好”、“反复去买XX”，你就要果断判定这是用户的喜好。
        2. 引用证据：回答时要具体说出是哪一天的记录。例如：“在3月7日的记录里，你提到...”
        3. 拒绝模棱两可：不要说“好像没有记录”，除非记忆片段真的完全无关。只要有相关线索，就给出一个肯定的、温暖的观察报告。
        4. 语言：必须使用简体中文。
        """

        try:
            response = self.llm.invoke([("system", system_prompt), ("human", query)])
            return response.content
        except Exception as e:
            return f"对话引擎故障: {e}"


ai_processor = AIService()
