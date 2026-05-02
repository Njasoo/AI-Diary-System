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

    def chat_with_graph_memory(self, query, context_docs, graph_data):
        """
        核心算法：Graph RAG 深度推理对话
        结合了：1. 非结构化文本(RAG) 2. 结构化关系(KG)
        """

        # 1. 构造文本背景 (原本的 RAG 内容)
        text_context = ""
        for i, doc in enumerate(context_docs):
            date = doc["metadata"].get("date", "未知日期")
            text_context += f"【日记原文 {i+1}】(日期: {date}): {doc['content']}\n"

        # 2. 构造图谱逻辑背景 (老师要求的知识图谱维度)
        # graph_data 格式预期为：[{'source': '我', 'rel': 'MENTIONS', 'target': '内山书店', 'date': '...'}, ...]
        graph_context = ""
        if graph_data:
            graph_context = "\n".join(
                [
                    f"逻辑关联：实体[{item['source']}] --({item['rel']})--> 实体[{item['target']}] (记录于: {item['date']})"
                    for item in graph_data
                ]
            )
        else:
            graph_context = "暂无直接逻辑关联。"

        # 3. 升级版 System Prompt (突出图谱推理)
        system_prompt = f"""
        你是一个拥有【时序知识图谱】感知能力的智能助手。你不仅能阅读日记，还能看透行为与实体间的深层逻辑。
        
        【参考的知识图谱关系】：
        {graph_context}
        
        【参考的日记原文】：
        {text_context}
        
        【回复指令】：
        1. 逻辑优先：在回答“为什么”或“联系”时，优先参考【知识图谱关系】。例如：如果图谱显示“加班”指向“消极情绪”，请直接指出这种因果链。
        2. 事实溯源：引用证据时，请结合日期。如果是从图谱推导出的，请说“根据你的行为逻辑...”；如果是从日记读到的，请说“你曾在日记里提到...”。
        3. 态度挖掘：特别留意用户对同一实体（如某个人或某件事）在不同时间的评价，指出其态度的阶段性转变。
        4. 语言：必须使用简体中文，语气亲切。
        """

        try:
            # 这里的调用逻辑保持不变
            response = self.llm.invoke([("system", system_prompt), ("human", query)])
            return response.content
        except Exception as e:
            return f"Graph RAG 引擎故障: {e}"

    def predict_event_logic(self, event_name, graph_data):
        """
        基于图谱路径的行为/事件预测 (LLM 完成)
        """
        # 将图谱中关于这个事件的链条提取出来
        logic_chain = "\n".join(
            [
                f"{item['date']}: {item['source']} --({item['rel']})--> {item['target']}"
                for item in graph_data
            ]
        )

        system_prompt = f"""
        你是一个行为预测专家。请根据以下关于“{event_name}”的时序逻辑链，完成预测：
        
        【逻辑链条】：
        {logic_chain}
        
        【任务】：
        1. 进度评估：该事件目前的完成度（百分比）。
        2. 风险预测：根据用户的态度转变（比如从积极变为感到消极），预测下一步可能出现的行为障碍。
        3. 认知指引：识别用户是否有“习惯性放弃”或“完美主义偏差”等认知局限，并给出修正建议。
        """

        try:
            response = self.llm.invoke(
                [("system", system_prompt), ("human", f"请复盘并预测：{event_name}")]
            )
            return response.content
        except Exception as e:
            return f"推演失败: {e}"


ai_processor = AIService()
