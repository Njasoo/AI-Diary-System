# backend/diary/event_service.py
from django.db import models
import json
import re
from .ai_services import ai_processor
from .vector_service import vector_db
from .models import GraphEdge, GraphNode


class EventService:
    @staticmethod
    def analyze_event_progress(user, event_keyword):
        """
        升级版算法：基于知识图谱子图提取的事件复盘
        """
        try:
            # --- 算法第一步：子图召回 (Subgraph Retrieval) ---
            # 在图谱中寻找包含关键词的节点及其一度关联的所有边
            related_nodes = GraphNode.objects.filter(
                user=user, name__icontains=event_keyword
            )
            node_ids = related_nodes.values_list("id", flat=True)

            # 抓取这些节点涉及的所有逻辑关系
            edges = (
                GraphEdge.objects.filter(user=user)
                .filter(
                    models.Q(source_id__in=node_ids) | models.Q(target_id__in=node_ids)
                )
                .order_by("timestamp")
            )

            # 格式化图谱证据
            graph_evidence = []
            for edge in edges:
                graph_evidence.append(
                    {
                        "date": edge.timestamp.strftime("%Y-%m-%d"),
                        "logic": f"{edge.source.name} --({edge.relation})--> {edge.target.name}",
                    }
                )

            # --- 算法第二步：向量召回原文 (Vector Retrieval) ---
            # 依然保留 RAG，作为细节补充
            vector_res = vector_db.query_memory(
                user_id=user.id, query_text=event_keyword, n_results=10
            )
            text_context = vector_res["documents"][0] if vector_res["documents"] else []

            # --- 算法第三步：知识融合推理 (Knowledge Fusion) ---
            event_prompt = f"""
            你是一个具备图谱推理能力的行为分析专家。
            请分析关于“{event_keyword}”的【结构化图谱证据】和【日记原文】，生成复盘报告。

            【图谱逻辑证据（核心依据）】：
            {json.dumps(graph_evidence, ensure_ascii=False)}

            【日记细节补充】：
            {json.dumps(text_context, ensure_ascii=False)}

            【报告要求】：
            1. 时间线梳理：必须基于图谱证据中的日期，指出事件的起止和关键里程碑。
            2. 进度评估：分析任务节点的完成情况，给出百分比进度。
            3. 心理轨迹：观察“导致”和“感到”关系链，描述心理压力如何演变。
            4. 态度转变：识别用户在不同阶段对“{event_keyword}”关联节点的态度变化。
            5. 完工预测：给出预计结束的时间。

            请以 JSON 格式返回：{{ "timeline": [], "progress": "", "emotional_arc": "", "prediction": "", "attitude_shift": "" }}
            """

            response = ai_processor.llm.invoke(
                [("system", event_prompt), ("human", f"分析事件：{event_keyword}")]
            )

            clean_text = re.sub(
                r"<think>.*?</think>", "", response.content, flags=re.DOTALL
            ).strip()
            json_match = re.search(r"\{.*\}", clean_text, re.DOTALL)
            return json.loads(json_match.group()) if json_match else None

        except Exception as e:
            print(f"事件分析失败: {e}")
            return None


event_service = EventService()
