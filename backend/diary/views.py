import json
import datetime
from datetime import date
from django.shortcuts import get_object_or_404
from django.contrib.auth.models import User

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated

from .models import DiaryEntry, UserProfile
from .ai_services import ai_processor
from .vector_service import vector_db
from .services import profile_service, weibo_service
from .recommend_service import recommend_service
from .event_service import event_service


class WeiboSyncView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        uid = request.data.get("weibo_uid")
        if not uid:
            return Response({"error": "请输入微博 UID"}, status=400)

        # 保存或更新该用户的 UID
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        profile.weibo_uid = uid
        profile.save()

        # 执行同步
        count = weibo_service.sync_weibo(request.user, uid)

        if count > 0:
            return Response(
                {"message": f"同步成功！新增 {count} 条记忆", "count": count}
            )
        else:
            # 这里给前端一个明确提示
            return Response(
                {"error": "未发现新博文（可能内容已存在或UID隐私限制）"}, status=400
            )


# ==========================================
# 1. 认证与用户管理
# ==========================================


class RegisterView(APIView):
    """用户注册接口"""

    permission_classes = [AllowAny]

    def post(self, request):
        username = request.data.get("username")
        password = request.data.get("password")
        if not username or not password:
            return Response(
                {"error": "用户名和密码不能为空"}, status=status.HTTP_400_BAD_REQUEST
            )

        if User.objects.filter(username=username).exists():
            return Response(
                {"error": "用户名已存在"}, status=status.HTTP_400_BAD_REQUEST
            )

        User.objects.create_user(username=username, password=password)
        return Response({"message": "注册成功"}, status=status.HTTP_201_CREATED)


# ==========================================
# 2. 日记基础操作 (CRUD)
# ==========================================


class SaveDiaryView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        content = request.data.get("content")
        custom_date = request.data.get("custom_date")  # 获取传入的自定义日期

        if not content:
            return Response({"error": "内容不能为空"}, status=400)

        # 1. 第一步：实例化对象，但不立即写入数据库 (不要用 objects.create)
        diary = DiaryEntry(content=content, user=request.user)

        # 2. 第二步：手动覆盖日期
        if custom_date:
            # 即使有 auto_now_add=True，在第一次 save 之前手动赋值是可以覆盖的
            diary.created_at = custom_date

        # 3. 执行第一次保存（确定 ID 和日期）
        diary.save()

        # --- 后面的 AI 分析逻辑保持不变 ---
        ai_result = ai_processor.analyze_diary(content)

        if ai_result:
            diary.sentiment_score = ai_result.get("sentiment_score", 0)
            diary.behavior_tags = json.dumps(
                ai_result.get("behavior_tags", []), ensure_ascii=False
            )
            diary.summary = ai_result.get("summary", "")
            diary.synthetic_queries = json.dumps(
                ai_result.get("synthetic_queries", []), ensure_ascii=False
            )
            # 第二次保存（更新 AI 分析结果）
            diary.save()

            enhanced_text = f"{content}\n合成问题: {' '.join(ai_result.get('synthetic_queries', []))}"
        else:
            enhanced_text = content

        # 4. 执行向量库存储（确保读取的是 diary 对象里最终确定的日期）
        # 如果 diary.created_at 是字符串，直接用；如果是 datetime 对象，用 strftime
        date_str = (
            diary.created_at
            if isinstance(diary.created_at, str)
            else diary.created_at.strftime("%Y-%m-%d")
        )

        vector_db.add_memory(
            diary_id=diary.id,
            user_id=request.user.id,
            text=enhanced_text,
            metadata={
                "date": date_str[:10],  # 只取 YYYY-MM-DD
                "sentiment": diary.sentiment_score,
            },
        )

        return Response(
            {
                "message": "保存成功",
                "id": diary.id,
                "date": date_str,
                "ai_analysis": ai_result,
            }
        )


class DiaryListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        entries = DiaryEntry.objects.filter(user=request.user).order_by("-created_at")
        data = []
        for e in entries:
            data.append(
                {
                    "id": e.id,
                    "content": e.content,
                    "date": e.created_at.strftime("%Y-%m-%d %H:%M"),
                    "sentiment": e.sentiment_score,
                    "summary": e.summary,
                    "behavior_tags": e.behavior_tags,
                    "source": e.source,  # 【关键】：这里一定要吐出 source 字段
                }
            )
        return Response(data)


class DiaryDetailView(APIView):
    """单条日记的查看、修改与删除"""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        # 确保只能查询属于自己的日记
        diary = get_object_or_404(DiaryEntry, pk=pk, user=request.user)
        return Response(
            {
                "id": diary.id,
                "content": diary.content,
                "date": diary.created_at.strftime("%Y-%m-%d %H:%M"),
                "sentiment": diary.sentiment_score,
                "summary": diary.summary,
                "behavior_tags": diary.behavior_tags,
            }
        )

    def put(self, request, pk):
        diary = get_object_or_404(DiaryEntry, pk=pk, user=request.user)
        new_content = request.data.get("content")
        if not new_content:
            return Response({"error": "内容不能为空"}, status=400)

        diary.content = new_content
        # 重新 AI 分析与重构向量库
        ai_result = ai_processor.analyze_diary(new_content)
        if ai_result:
            diary.sentiment_score = ai_result.get("sentiment_score", 0)
            diary.behavior_tags = json.dumps(
                ai_result.get("behavior_tags", []), ensure_ascii=False
            )
            diary.summary = ai_result.get("summary", "")
            diary.synthetic_queries = json.dumps(
                ai_result.get("synthetic_queries", []), ensure_ascii=False
            )
        diary.save()

        # 同步更新向量库 (upsert 会覆盖旧 ID 的向量)
        enhanced_text = f"{new_content}\n合成问题: {' '.join(ai_result.get('synthetic_queries', []))}"
        vector_db.update_memory(
            diary_id=diary.id,
            user_id=request.user.id,
            text=enhanced_text,
            metadata={
                "date": diary.created_at.strftime("%Y-%m-%d"),
                "sentiment": diary.sentiment_score,
            },
        )
        return Response({"message": "更新成功", "ai_analysis": ai_result})

    def delete(self, request, pk):
        diary = get_object_or_404(DiaryEntry, pk=pk, user=request.user)
        # 同步删除向量和 MySQL
        vector_db.delete_memory(diary.id)
        diary.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ==========================================
# 3. 智能分析与预测
# ==========================================


class SentimentTrendView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # 1. 获取数据
        entries = DiaryEntry.objects.filter(user=request.user).order_by("created_at")[
            :14
        ]
        if not entries:
            return Response(
                {"trend": [], "prediction": "暂无数据", "advice": "开始写日记吧！"}
            )

        data = [
            {"date": e.created_at.strftime("%m-%d"), "score": e.sentiment_score}
            for e in entries
        ]
        scores = [d["score"] for d in data]

        # 2. 改进的数学逻辑：计算近期斜率 (Slope)
        prediction = "波动平稳"
        advice = "保持目前的生活节奏，规律作息。"

        if len(scores) >= 3:
            recent = scores[-3:]
            avg_score = sum(recent) / len(recent)  # 计算最近均值
            avg_delta = (recent[2] - recent[0]) / 2  # 计算趋势斜率

            # 逻辑优先级：先看趋势，再看绝对水平
            if avg_delta > 0.3:
                prediction = "显著回升"
                advice = "检测到你的情绪正在积极好转，请继续保持！"
            elif avg_delta < -0.3:
                prediction = "下滑风险"
                advice = "近期情绪出现明显下滑，建议及时排解压力。"

            # --- 核心改进：处理“平稳”但“极端”的情况 ---
            elif abs(avg_delta) <= 0.2:  # 趋势平稳（斜率小）
                if avg_score < -0.4:  # 持续处于低谷
                    prediction = "持续低落"
                    advice = "你已连续多日处于低落状态，这可能意味着长期的心理积压，建议尝试运动或寻求朋友倾诉。"
                elif avg_score > 0.5:  # 持续处于高峰
                    prediction = "状态极佳"
                    advice = "你近期的精神状态非常饱满，保持这种积极的思维模式。"
                else:
                    prediction = "情绪平稳"
                    advice = "目前生活节奏稳定，建议继续保持规律作息。"

        return Response({"trend": data, "prediction": prediction, "advice": advice})


class UserInsightView(APIView):
    """人物画像洞察"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        # 核心：必须传入 request.user，只分析该用户数据
        portrait = profile_service.update_user_portrait(user=request.user)
        if not portrait:
            return Response({"error": "画像生成失败，可能记录不足"}, status=500)
        return Response({"status": "success", "persona_report": portrait})


class DiaryChatView(APIView):
    """RAG 对话接口"""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        query = request.data.get("query")
        if not query:
            return Response({"error": "提问内容不能为空"}, status=400)

        try:
            # 1. 向量检索，只找当前用户的日记 (where user_id=...)
            results = vector_db.query_memory(
                user_id=request.user.id, query_text=query, n_results=10
            )
            # 这里的documents就是enhanced_text
            if (
                not results
                or not results["documents"]
                or len(results["documents"][0]) == 0
            ):
                return Response(
                    {
                        "query": query,
                        "answer": "记忆库里还没相关记录呢",
                        "source_memories": [],
                    }
                )

            scored_docs = []
            today = date.today()

            for i in range(len(results["documents"][0])):
                content = results["documents"][0][i]
                meta = results["metadatas"][0][i]
                dist = results["distances"][0][i] if "distances" in results else 1.0
                sim_score = 1.0 / (1.0 + dist)

                try:
                    d_str = meta.get("date", today.strftime("%Y-%m-%d"))
                    diary_date = datetime.datetime.strptime(d_str, "%Y-%m-%d").date()
                    sentiment = abs(float(meta.get("sentiment", 0)))
                except:
                    diary_date = today
                    sentiment = 0

                days_diff = (today - diary_date).days
                time_decay = 1.0 / (1.0 + 0.01 * days_diff)
                final_score = (sim_score * 0.5) + (time_decay * 0.3) + (sentiment * 0.2)

                scored_docs.append(
                    {"content": content, "metadata": meta, "final_score": final_score}
                )

            scored_docs.sort(key=lambda x: x["final_score"], reverse=True)
            context_docs = scored_docs[:5]  # 提升到 Top 5 增加推断力

            answer = ai_processor.chat_with_memory(query, context_docs)
            return Response(
                {"query": query, "answer": answer, "source_memories": context_docs}
            )

        except Exception as e:
            return Response({"error": f"系统内部错误: {str(e)}"}, status=500)


class PersonalizedRecommendView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        recommendations = recommend_service.get_personalized_recommendations(
            request.user
        )
        return Response({"recommendations": recommendations})


class EventProgressView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        keyword = request.data.get("keyword")  # 用户想要分析的大事件，如“毕设”
        if not keyword:
            return Response({"error": "请输入要分析的事件关键词"}, status=400)

        report = event_service.analyze_event_progress(request.user, keyword)
        if not report:
            return Response({"error": "无法根据现有记忆生成报告"}, status=404)

        return Response(report)
