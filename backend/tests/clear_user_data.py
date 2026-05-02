import os
import sys
import django

# 1. 动态设置项目路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(project_root)

# 2. 设置 Django 环境变量
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.settings")
django.setup()

# 3. 导入模型
from django.contrib.auth.models import User
from diary.models import DiaryEntry, UserProfile, GraphNode, GraphEdge
from diary.vector_service import vector_db


def clear_user_full_data(username):
    """彻底删除指定用户的所有数据：日记、向量、图谱、画像状态"""
    try:
        user = User.objects.get(username=username)

        # 1. 获取日记
        diaries = DiaryEntry.objects.filter(user=user)
        total_diaries = diaries.count()

        print(f"警告：正在为用户 [{username}] 执行全量数据清理...")

        # --- A. 清理向量库 (ChromaDB) ---
        deleted_vec = 0
        for diary in diaries:
            vector_db.delete_memory(diary.id)
            deleted_vec += 1
        print(f"✅ 向量库已清空 ({deleted_vec} 条记录)")

        # --- B. 清理知识图谱 (MySQL) ---
        # GraphEdge 会因为 DiaryEntry 的 CASCADE 自动删除，
        # 但 GraphNode 需要手动清理
        nodes = GraphNode.objects.filter(user=user)
        node_count = nodes.count()
        nodes.delete()
        print(f"✅ 知识图谱节点已清空 ({node_count} 个节点)")

        # --- C. 重置用户画像状态 (MySQL) ---
        profile = UserProfile.objects.filter(user=user).first()
        if profile:
            profile.behavior_class = ""
            profile.thinking_class = ""
            profile.emotion_class = ""
            profile.aesthetic_class = ""
            profile.portrait_data = {}
            profile.last_analyzed_id = None
            profile.save()
            print(f"✅ 用户画像分类已重置")

        # --- D. 删除日记原文 (MySQL) ---
        diaries.delete()
        print(f"✅ 日记原文已清空 ({total_diaries} 篇)")

        print(f"\n✨ 用户 [{username}] 已恢复到初始状态。")

    except User.DoesNotExist:
        print(f"❌ 错误：找不到用户名为 [{username}] 的用户。")
    except Exception as e:
        print(f"❌ 清理失败: {e}")


if __name__ == "__main__":
    target_user = "luxun"
    confirm = input(f"确认要【彻底重置】用户 [{target_user}] 的所有数据吗？(yes/no): ")
    if confirm.lower() == "yes":
        clear_user_full_data(target_user)
    else:
        print("操作已取消。")
