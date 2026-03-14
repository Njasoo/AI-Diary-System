import os
import sys
import django

# 1. 动态设置项目路径，确保能找到 backend 文件夹
# 这里的路径逻辑是：找到 tests 文件夹的父文件夹（即项目根目录）
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(project_root)

# 2. 设置 Django 环境变量
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.settings")
django.setup()

# 3. 导入 Django 模型和向量库服务
from django.contrib.auth.models import User
from diary.models import DiaryEntry
from diary.vector_service import vector_db


def clear_user_diaries(username):
    """彻底删除指定用户的所有日记和向量记忆"""
    try:
        # 获取用户对象
        user = User.objects.get(username=username)

        # 查找日记
        diaries = DiaryEntry.objects.filter(user=user)
        total_count = diaries.count()

        if total_count == 0:
            print(f"提示：用户 [{username}] 没有任何日记记录。")
            return

        print(f"警告：正在为用户 [{username}] 清理 {total_count} 条数据...")

        # --- 核心操作：同步清理 ---

        # 1. 同步清理向量库 (ChromaDB)
        # 注意：ChromaDB 需要一个一个 ID 删，或者传 ID 列表
        # 我们用循环处理最稳妥，确保每条记忆都消失
        deleted_count = 0
        for diary in diaries:
            vector_db.delete_memory(diary.id)
            deleted_count += 1
            if deleted_count % 10 == 0:
                print(f"已从向量库移除 {deleted_count} 条记忆...")

        # 2. 物理删除数据库记录 (MySQL)
        diaries.delete()

        print(
            f"✅ 清理完成！用户 [{username}] 的数据已彻底从 MySQL 和 ChromaDB 中抹除。"
        )

    except User.DoesNotExist:
        print(f"❌ 错误：找不到用户名为 [{username}] 的用户。")
    except Exception as e:
        print(f"❌ 清理过程中发生异常: {e}")


if __name__ == "__main__":
    # 你可以随时在这里修改你想清理的用户名
    target_user = "luxun"

    # 简单的二次确认，防止误操作
    confirm = input(
        f"确认要清空用户 [{target_user}] 的所有日记和 AI 记忆吗？(yes/no): "
    )
    if confirm.lower() == "yes":
        clear_user_diaries(target_user)
    else:
        print("操作已取消。")
