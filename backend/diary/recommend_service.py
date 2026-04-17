# backend/diary/recommend_service.py
import json
import re
from .models import UserProfile, DiaryEntry
from .ai_services import ai_processor


class RecommendService:
    @staticmethod
    def get_personalized_recommendations(user):
        """
        独立推荐模块：基于画像和最新情绪状态生成建议
        """
        try:
            # 1. 获取用户画像数据
            profile = UserProfile.objects.filter(user=user).first()
            if not profile or not profile.portrait_data:
                return {
                    "type": "info",
                    "content": "正在积攒数据，请多写几篇日记以解锁个性化推荐。",
                }

            portrait = profile.portrait_data

            # 2. 获取最新的一条情感得分（了解当前心情）
            latest_diary = (
                DiaryEntry.objects.filter(user=user).order_by("-created_at").first()
            )
            current_sentiment = latest_diary.sentiment_score if latest_diary else 0

            # 3. 构造推荐 Prompt
            recommend_prompt = f"""
            你是一个资深的私人生活教练。请根据以下用户的“数字化画像”和“当前情绪”，提供3条个性化的生活建议。
            
            【用户画像】：
            - 行为习惯：{portrait.get('behavior_patterns')}
            - 思维模式：{portrait.get('thinking_habits')}
            - 情感底色：{portrait.get('emotional_tone')}
            - 审美偏好：{portrait.get('aesthetic_preference')}
            
            【当前情绪分】：{current_sentiment} (-1到1，越低代表心情越差)

            【输出要求】：
            1. 分别从“精神慰藉（音乐/艺术）”、“行为调整（运动/社交）”、“认知提升（书籍/反思）”三个维度给建议。
            2. 每条建议要具体到某些流派或动作（例如：不要只说听音乐，要说听XXX风格的音乐）。
            3. 以严格的 JSON 数组格式返回，每个对象包含 title 和 description 两个字段。
            4. 必须使用简体中文。
            """

            # 4. 调用 AI
            response = ai_processor.llm.invoke(
                [("system", recommend_prompt), ("human", "给我今天的建议")]
            )

            # 5. 解析并返回
            clean_text = re.sub(
                r"<think>.*?</think>", "", response.content, flags=re.DOTALL
            ).strip()
            json_match = re.search(r"\[.*\]", clean_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            return []

        except Exception as e:
            print(f"推荐生成失败: {e}")
            return []


recommend_service = RecommendService()
