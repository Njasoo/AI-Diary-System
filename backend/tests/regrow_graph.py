import os
import sys
import django
import json

# 1. 设置 Django 环境
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(project_root)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.settings")
django.setup()

# 2. 导入模型和工具
from django.contrib.auth.models import User
from diary.models import DiaryEntry, GraphNode, GraphEdge
from diary.nlp_utils import kg_processor


def regrow_knowledge_graph():
    processor = kg_processor

    # 获取系统中所有的日记记录
    diaries = DiaryEntry.objects.all()
    total = diaries.count()

    print(f"🚀 开始重织知识图谱，共检测到 {total} 篇日记...")

    # 清理旧数据，确保重新构建最纯净的网状结构
    confirm = input("是否清空现有图谱数据以重新构建网状结构？(y/n): ")
    if confirm.lower() == "y":
        GraphEdge.objects.all().delete()
        GraphNode.objects.all().delete()
        print("🗑️ 旧图谱数据已清空。")

    for i, diary in enumerate(diaries):
        try:
            content = diary.content
            user = diary.user

            # 使用 NLP 工具提取数据
            kg_data = processor.extract_graph_data(content)

            behavior_nodes = []
            entity_nodes = []

            # A. 建立/获取根节点 [用户]
            me_node, _ = GraphNode.objects.get_or_create(
                user=user, name=user.username, label="Person"
            )

            # B. 建立行为节点
            for b_name in kg_data["behaviors"]:
                b_node, _ = GraphNode.objects.get_or_create(
                    user=user, name=b_name, label="Behavior"
                )
                # 【修正】：增加 .objects
                GraphEdge.objects.get_or_create(
                    user=user,
                    source=me_node,
                    target=b_node,
                    relation="进行",
                    diary=diary,
                    timestamp=diary.created_at,
                )
                behavior_nodes.append(b_node)

            # C. 建立实体节点
            for ent in kg_data["entities"]:
                ent_node, _ = GraphNode.objects.get_or_create(
                    user=user, name=ent["name"], label=ent["label"]
                )
                # 【修正】：增加 .objects
                GraphEdge.objects.get_or_create(
                    user=user,
                    source=me_node,
                    target=ent_node,
                    relation="提到",
                    diary=diary,
                    timestamp=diary.created_at,
                )
                entity_nodes.append(ent_node)

            # D. 建立情绪节点
            score = kg_data["sentiment_score"]
            sentiment_label = (
                "积极" if score > 0.2 else "消极" if score < -0.2 else "中性"
            )
            emo_node, _ = GraphNode.objects.get_or_create(
                user=user, name=sentiment_label, label="Emotion"
            )
            # 【修正】：增加 .objects
            GraphEdge.objects.get_or_create(
                user=user,
                source=me_node,
                target=emo_node,
                relation="感到",
                diary=diary,
                timestamp=diary.created_at,
            )

            # E. 【织造横向因果网】
            for b_node in behavior_nodes:
                # 1. 行为 -> 情绪
                GraphEdge.objects.get_or_create(
                    user=user,
                    source=b_node,
                    target=emo_node,
                    relation="导致",
                    diary=diary,
                    timestamp=diary.created_at,
                )
                # 2. 行为 -> 实体
                for e_node in entity_nodes:
                    GraphEdge.objects.get_or_create(
                        user=user,
                        source=b_node,
                        target=e_node,
                        relation="关联",
                        diary=diary,
                        timestamp=diary.created_at,
                    )

            if (i + 1) % 5 == 0:
                print(f"进度: {i+1}/{total} 篇已完成...")

        except Exception as e:
            print(f"❌ 处理日记 ID {diary.id} 时出错: {e}")

    print(f"✨ 重织完成！共处理 {total} 篇日记。")


if __name__ == "__main__":
    regrow_knowledge_graph()
