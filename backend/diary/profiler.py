import numpy as np
from django.utils import timezone
from .models import GraphNode, GraphEdge, DiaryEntry


class KGMultiClassifier:
    """基于时序知识图谱特征的多分类画像模型"""

    def _get_graph_metrics(self, user):
        """
        特征工程：从 MySQL 图谱中提取结构化数学特征
        """
        # A. 社交活跃度特征 (MENTIONS 关系连接 PERSON 节点的数量)
        social_edges = GraphEdge.objects.filter(
            user=user, relation="MENTIONS", target__label="PERSON"
        ).count()

        # B. 行为多样性特征 (去重后的 Behavior 节点数)
        unique_actions = GraphNode.objects.filter(user=user, label="Behavior").count()

        # C. 情感分布特征 (计算积极/消极边的比例)
        pos_edges = GraphEdge.objects.filter(user=user, target__name="积极").count()
        neg_edges = GraphEdge.objects.filter(user=user, target__name="消极").count()

        # 计算平衡值 (-1 到 1)
        total_emo = pos_edges + neg_edges
        sentiment_balance = (pos_edges - neg_edges) / (total_emo + 1)

        # D. 时序稳定性特征 (计算行为发生时间的小时标准差)
        behavior_times = GraphEdge.objects.filter(
            user=user, relation="EXECUTE"
        ).values_list("timestamp", flat=True)

        if behavior_times and len(behavior_times) > 1:
            # 提取小时数进行波动分析
            hours = [t.hour for t in behavior_times]
            time_volatility = float(np.std(hours))
        else:
            # 数据不足时，假定波动较大（即不判定为自律）
            time_volatility = 5.0

        return {
            "social": social_edges,
            "actions": unique_actions,
            "balance": sentiment_balance,
            "volatility": time_volatility,
        }

    def predict_all_dimensions(self, user):
        """
        多分类判定算法：基于提取的特征向量进行类别映射
        """
        # 【关键修正】：使用 self. 调用类内部方法
        metrics = self._get_graph_metrics(user)

        # 1. 行为模式分类
        # 如果时间波动小且动作多 -> 自律；如果社交多 -> 社交；否则被动
        if metrics["volatility"] < 3.0 and metrics["actions"] > 3:
            b_class = "规律自律型"
        elif metrics["social"] > 5:
            b_class = "社交导向型"
        else:
            b_class = "散漫被动型"

        # 2. 思维模式分类
        if metrics["balance"] > 0.2:
            t_class = "正向成长型"
        elif metrics["balance"] < -0.2:
            t_class = "深刻内省型"
        else:
            t_class = "中性理性型"

        # 3. 情感模式分类
        if abs(metrics["balance"]) < 0.3:
            e_class = "情绪稳定型"
        else:
            e_class = "情感敏感型"

        # 4. 艺术审美分类
        # 检查图谱中是否包含艺术、书籍、音乐相关的节点
        has_art = GraphNode.objects.filter(
            user=user, label__in=["WORK_OF_ART", "ORG", "FAC"]  # 对应 spaCy 的标签
        ).exists()
        a_class = "人文艺术型" if has_art else "实用主义型"

        return {
            "behavior": b_class,
            "thinking": t_class,
            "emotion": e_class,
            "aesthetic": a_class,
            "raw_metrics": metrics,
        }


# 实例化对象
kg_classifier = KGMultiClassifier()
