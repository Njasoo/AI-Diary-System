import json
import datetime
from datetime import date
from django.shortcuts import get_object_or_404
from django.contrib.auth.models import User

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated

from .nlp_utils import kg_processor  # 导入我们之前写的工具
from .models import GraphNode, GraphEdge  # 导入新模型
from .models import DiaryEntry, UserProfile
from .ai_services import ai_processor
from .vector_service import vector_db
from .services import profile_service, weibo_service
from .recommend_service import recommend_service
from .event_service import event_service

# backend/diary/views.py


class GraphExplorerView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # 1. 定义翻译和图标大小
        label_map = {
            "Person": "用户",
            "nr": "人物",
            "ns": "地点",
            "nt": "机构",
            "nz": "专名",
            "Emotion": "情绪",
            "Behavior": "行为",
        }
        rel_map = {
            "MENTIONS": "提到",
            "EXECUTE": "进行",
            "FEELS": "感到",
            "DOES": "动作",
        }

        # 2. 获取当前用户全量点和线
        nodes = GraphNode.objects.filter(user=request.user)
        edges = GraphEdge.objects.filter(user=request.user)

        nodes_data = []
        node_ids = set()

        for n in nodes:
            nodes_data.append(
                {
                    "id": str(n.id),  # 强制转字符串
                    "name": n.name,
                    "symbolSize": 45 if n.label == "Person" else 25,
                    "category": label_map.get(n.label, n.label),
                }
            )
            node_ids.add(n.id)

        links_data = []
        for e in edges:
            # 只有当源点和目标点都在 node 列表里时才连接
            if e.source_id in node_ids and e.target_id in node_ids:
                links_data.append(
                    {
                        "source": str(e.source_id),  # 必须是字符串
                        "target": str(e.target_id),  # 必须是字符串
                        "value": rel_map.get(e.relation, e.relation),
                        "label": {"show": True},  # 强制显示线上文字
                    }
                )

        return Response(
            {
                "nodes": nodes_data,
                "links": links_data,
                "categories": [{"name": v} for v in label_map.values()],
            }
        )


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
        custom_date = request.data.get("custom_date")

        if not content:
            return Response({"error": "内容不能为空"}, status=400)

        # 1. 基础存储：实例化 DiaryEntry 对象
        diary = DiaryEntry(content=content, user=request.user)
        if custom_date:
            diary.created_at = custom_date
        diary.save()  # 第一次保存，获取 ID 供后续图谱边关联

        # =====================================================
        # 2. 【核心算法：时序知识图谱构建 - 网状逻辑版】
        # 满足老师要求的：实体抽取、行为抽取、对齐动作、因果关联
        # =====================================================
        try:
            # A. 使用本地轻量化模型抽取数据 (jieba + SnowNLP)
            # 获取 processor 实例
            processor = get_kg_processor()
            kg_data = processor.extract_graph_data(content)

            # --- 节点暂存容器，用于构建横向关联 ---
            behavior_nodes = []
            entity_nodes = []

            # B. 建立/获取根节点：[用户] (实现用户实体对齐)
            me_node, _ = GraphNode.objects.get_or_create(
                user=request.user, name=request.user.username, label="Person"
            )

            # C. 行为节点提取与纵向连线
            for b_name in kg_data["behaviors"]:
                b_node, _ = GraphNode.objects.get_or_create(
                    user=request.user, name=b_name, label="Behavior"
                )
                # 连线：[用户] --(进行)--> [行为]
                GraphEdge.objects.create(
                    user=request.user,
                    source=me_node,
                    target=b_node,
                    relation="进行",
                    diary=diary,
                    timestamp=diary.created_at,
                )
                behavior_nodes.append(b_node)

            # D. 实体节点提取与纵向连线 (人物、地点等)
            for ent in kg_data["entities"]:
                ent_node, _ = GraphNode.objects.get_or_create(
                    user=request.user, name=ent["name"], label=ent["label"]
                )
                # 连线：[用户] --(提到)--> [实体]
                GraphEdge.objects.create(
                    user=request.user,
                    source=me_node,
                    target=ent_node,
                    relation="提到",
                    diary=diary,
                    timestamp=diary.created_at,
                )
                entity_nodes.append(ent_node)

            # E. 情感节点提取与纵向连线
            score = kg_data["sentiment_score"]
            sentiment_label = (
                "积极" if score > 0.2 else "消极" if score < -0.2 else "中性"
            )
            emo_node, _ = GraphNode.objects.get_or_create(
                user=request.user, name=sentiment_label, label="Emotion"
            )
            # 连线：[用户] --(感到)--> [情绪]
            GraphEdge.objects.create(
                user=request.user,
                source=me_node,
                target=emo_node,
                relation="感到",
                diary=diary,
                timestamp=diary.created_at,
            )

            # F. 【核心升级：构建横向因果/关联网络 - 织网动作】
            # 逻辑：行为是原因，情绪和实体是结果或对象
            for b_node in behavior_nodes:
                # 行为 -> 情绪 (因果链：如 熬夜导致消极)
                GraphEdge.objects.create(
                    user=request.user,
                    source=b_node,
                    target=emo_node,
                    relation="导致",
                    diary=diary,
                    timestamp=diary.created_at,
                )
                # 行为 -> 实体 (动作指向：如 买关联书)
                for e_node in entity_nodes:
                    GraphEdge.objects.create(
                        user=request.user,
                        source=b_node,
                        target=e_node,
                        relation="关联",
                        diary=diary,
                        timestamp=diary.created_at,
                    )

            # 将传统模型算出的情感分存入数据库字段
            diary.sentiment_score = score
            diary.save()

        except Exception as e:
            print(f"知识图谱织网失败: {e}")

        # =====================================================
        # 3. 大模型增强：生成摘要和合成查询 (用于 RAG 检索)
        # =====================================================
        ai_result = ai_processor.analyze_diary(content)

        if ai_result:
            diary.behavior_tags = json.dumps(
                ai_result.get("behavior_tags", []), ensure_ascii=False
            )
            diary.summary = ai_result.get("summary", "")
            diary.synthetic_queries = json.dumps(
                ai_result.get("synthetic_queries", []), ensure_ascii=False
            )
            diary.save()  # 第二次保存

            enhanced_text = f"{content}\n合成问题: {' '.join(ai_result.get('synthetic_queries', []))}"
        else:
            enhanced_text = content

        # 4. 向量库存储 (RAG 核心)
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
                "date": date_str[:10],
                "sentiment": diary.sentiment_score,
            },
        )

        return Response(
            {
                "message": "保存成功，时序知识图谱已重构为网状结构",
                "id": diary.id,
                "ai_analysis": ai_result,
            }
        )


class DiaryListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # 1. 获取过滤参数
        keyword = request.query_params.get("keyword", "")
        source = request.query_params.get("source", "")

        # 2. 基础查询：当前用户
        queryset = DiaryEntry.objects.filter(user=request.user)

        # 3. 按关键词过滤
        if keyword:
            queryset = queryset.filter(content__icontains=keyword)

        # 4. 按来源过滤
        if source:
            queryset = queryset.filter(source=source)

        entries = queryset.order_by("-created_at")

        # 5. 序列化返回
        data = [
            {
                "id": e.id,
                "content": e.content,
                "date": e.created_at.strftime("%Y-%m-%d %H:%M"),
                "sentiment": e.sentiment_score,
                "summary": e.summary,
                "behavior_tags": e.behavior_tags,
                "source": e.source,
            }
            for e in entries
        ]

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
        entries = DiaryEntry.objects.filter(user=request.user).order_by("created_at")[
            :14
        ]
        if not entries:
            return Response(
                {"trend": [], "prediction": "数据不足", "advice": "请记录更多日记。"}
            )

        data = [
            {"date": e.created_at.strftime("%m-%d"), "score": e.sentiment_score}
            for e in entries
        ]
        scores = [d["score"] for d in data]

        prediction = "平稳"
        risk_level = "low"

        # --- 核心算法：简易指数平滑预测 (Exponential Smoothing) ---
        if len(scores) >= 3:
            alpha = 0.6  # 平滑系数
            # 计算平滑值 (S_t = α * Y_t + (1-α) * S_{t-1})
            s_t = scores[0]
            for i in range(1, len(scores)):
                s_t = alpha * scores[i] + (1 - alpha) * s_t

            # 预测值与当前均值的偏差
            if s_t < -0.3:
                prediction = "潜在压抑风险"
                risk_level = "high"
            elif s_t > 0.4:
                prediction = "情绪持续走高"
                risk_level = "low"

        # 联动画像库，给出针对性建议
        profile = UserProfile.objects.filter(user=request.user).first()
        aesthetic = profile.aesthetic_class if profile else "实用主义"

        advice = "目前状态不错，建议保持。"
        if risk_level == "high":
            # 根据画像推荐艺术内容（对应导师要求）
            if "艺术" in aesthetic:
                advice = "检测到情绪低落风险。根据您的审美画像，建议通过鉴赏古典画作或听一段巴赫的赋格曲来缓解认知闭环。"
            else:
                advice = "检测到情绪波动。建议暂时离开电子设备，进行一次户外有氧运动以打破消极思考。"

        return Response(
            {
                "trend": data,
                "prediction": prediction,
                "risk_level": risk_level,
                "advice": advice,
            }
        )


class UserInsightView(APIView):
    """人物画像洞察"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        # 调用秒级响应的 Service
        result = profile_service.update_user_portrait(user=request.user)

        if not result:
            return Response({"error": "记录不足，无法生成画像"}, status=200)

        return Response(
            {
                "status": "success",
                "classes": result["classes"],
                "persona_report": result["persona_report"],
            }
        )


class DiaryChatView(APIView):
    """升级版：加权 RAG + Graph 关联对话接口"""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        query = request.data.get("query")
        if not query:
            return Response({"error": "提问内容不能为空"}, status=400)

        try:
            # 1. 向量检索：初筛 10 条候选
            results = vector_db.query_memory(
                user_id=request.user.id, query_text=query, n_results=10
            )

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

            # 2. 原有加权算法：保留 0.5:0.3:0.2 逻辑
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

                # --- 这是你的核心算法，原样保留 ---
                final_score = (sim_score * 0.5) + (time_decay * 0.3) + (sentiment * 0.2)

                scored_docs.append(
                    {
                        "id": results["ids"][0][i],  # 拿到日记 ID，用于后面查图谱
                        "content": content,
                        "metadata": meta,
                        "final_score": final_score,
                    }
                )

            # 根据你的加权总分排序，取 Top 5
            scored_docs.sort(key=lambda x: x["final_score"], reverse=True)
            context_docs = scored_docs[:5]

            # =====================================================
            # 3. 【新增 Graph RAG 环节】：基于 Top 5 日记提取图谱关系
            # =====================================================
            diary_ids = [doc["id"] for doc in context_docs]
            # 查出这些日记在图谱里产生的所有“边”
            related_edges = GraphEdge.objects.filter(diary_id__in=diary_ids)

            graph_data = []
            for edge in related_edges:
                graph_data.append(
                    {
                        "source": edge.source.name,
                        "rel": edge.relation,
                        "target": edge.target.name,
                        "date": edge.timestamp.strftime("%Y-%m-%d"),
                    }
                )

            # 4. 调用 AI：传入原文 + 刚才提取的图谱关系
            # 注意：这里调用的是新改写的 chat_with_graph_memory
            answer = ai_processor.chat_with_graph_memory(
                query, context_docs, graph_data
            )

            return Response(
                {
                    "query": query,
                    "answer": answer,
                    "source_memories": context_docs,
                    "logic_graph": graph_data,  # 把逻辑链也返回给前端，演示时很高级
                }
            )

        except Exception as e:
            import traceback

            traceback.print_exc()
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
