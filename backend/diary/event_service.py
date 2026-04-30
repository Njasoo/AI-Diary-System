# backend/diary/event_service.py
import json
import re
from .ai_services import ai_processor
from .vector_service import vector_db


class EventService:
    @staticmethod
    def analyze_event_progress(user, event_keyword):
        """
        核心业务算法：事件全周期追踪与进度预测
        """
        try:
            # 1. 深度检索：这次我们取 Top 15，为了拿够足够的时间线样本
            results = vector_db.query_memory(
                user_id=user.id, query_text=event_keyword, n_results=15
            )

            if not results["documents"][0]:
                return None

            # 2. 整理检索到的资料（按时间排序）
            diaries = []
            for i in range(len(results["documents"][0])):
                diaries.append(
                    {
                        "content": results["documents"][0][i],
                        "date": results["metadatas"][0][i]["date"],
                    }
                )
            # 按日期从小到大排序，形成时间轴
            diaries.sort(key=lambda x: x["date"])

            # 3. 构造专门针对“大事件分析”的 Prompt
            event_prompt = f"""
            你是一个资深的个人行为分析专家和项目管理专家。
            请分析以下关于“{event_keyword}”的历史日记记录，生成一份深度的【事件分析报告】。
            
            【日记素材】：
            {json.dumps(diaries, ensure_ascii=False)}

            【报告要求】：
            1. 时间线梳理：明确该事件的起始日期，以及中间经历的几个关键里程碑。
            2. 进度评估：以百分比(%)形式评估目前事情的进展程度。
            3. 压力轨迹：描述作者在事情发展过程中，情绪、心理压力经历了什么变化？
            4. 完工预测：预计还需多长时间或多少步骤可以结束。
            5. 态度评估：作者对这件事情的态度是否发生过转变？（例如从兴奋到疲惫）。
            
            请以严格的 JSON 格式返回，包含字段：timeline (数组), progress (字符串), emotional_arc (字符串), prediction (字符串), attitude_shift (字符串)。
            """

            # 4. 调用 AI 推理
            response = ai_processor.llm.invoke(
                [("system", event_prompt), ("human", f"分析事件：{event_keyword}")]
            )

            # 5. 解析结果
            clean_text = re.sub(
                r"<think>.*?</think>", "", response.content, flags=re.DOTALL
            ).strip()
            json_match = re.search(r"\{.*\}", clean_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            return None

        except Exception as e:
            print(f"事件分析失败: {e}")
            return None


event_service = EventService()
