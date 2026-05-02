from django.db import models
from django.contrib.auth.models import User  # 使用 Django 自带的用户模型
import django.utils.timezone
from django.utils import timezone

created_at = models.DateTimeField(
    default=django.utils.timezone.now, verbose_name="创建时间"
)


# 1. 知识图谱节点表
class GraphNode(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=100)  # 节点名称：如“老张”、“跑步”、“焦虑”
    label = models.CharField(
        max_length=50
    )  # 节点类型：Person, Location, Behavior, Emotion, Art

    class Meta:
        unique_together = ("user", "name", "label")  # 保证同一个用户下不重复创建点


# 2. 知识图谱边表（带有时间属性，构成时序图谱）
class GraphEdge(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    source = models.ForeignKey(
        GraphNode, on_delete=models.CASCADE, related_name="out_edges"
    )
    target = models.ForeignKey(
        GraphNode, on_delete=models.CASCADE, related_name="in_edges"
    )
    relation = models.CharField(
        max_length=50
    )  # 关系：MENTIONS(提及), TRIGGER(触发), ENJOY(喜好)
    timestamp = models.DateTimeField(default=timezone.now)  # 时序属性
    diary = models.ForeignKey("DiaryEntry", on_delete=models.CASCADE)  # 溯源到哪篇日记


class DiaryEntry(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="diaries")
    content = models.TextField()

    # 【关键修改】：去掉 auto_now_add=True，改用 default=django.utils.timezone.now
    # 只有这样，Django 才会允许我们手动写入微博的过去时间
    created_at = models.DateTimeField(default=django.utils.timezone.now)

    # 确保 source 存在，且默认值为 manual
    source = models.CharField(max_length=20, default="manual")

    sentiment_score = models.FloatField(default=0.0)
    behavior_tags = models.TextField(blank=True)
    summary = models.TextField(blank=True)
    synthetic_queries = models.TextField(blank=True)

    def __str__(self):
        return f"{self.source} - {self.created_at}"


class UserProfile(models.Model):
    """用户人物画像表"""

    user = models.OneToOneField(User, on_delete=models.CASCADE)
    weibo_uid = models.CharField(max_length=50, blank=True, null=True)
    last_analyzed_id = models.IntegerField(
        null=True, blank=True, verbose_name="最后一次分析的日记ID"
    )

    # ======= 新增：四维分类标签（由多分类算法模型产出） =======
    # 存储具体的分类结果，例如：“自律型”、“回避型”、“稳定型”等
    behavior_class = models.CharField(
        max_length=50, blank=True, verbose_name="行为模式分类"
    )
    thinking_class = models.CharField(
        max_length=50, blank=True, verbose_name="思维模式分类"
    )
    emotion_class = models.CharField(
        max_length=50, blank=True, verbose_name="情感模式分类"
    )
    aesthetic_class = models.CharField(
        max_length=50, blank=True, verbose_name="审美偏好分类"
    )
    # =====================================================

    # 保留原有的 AI 详细描述字段，作为分类标签的深度补充
    portrait_data = models.JSONField(
        default=dict, verbose_name="画像多维数据(详细JSON)"
    )
    thinking_pattern = models.TextField(blank=True, verbose_name="思维模式深度分析")
    aesthetic_preference = models.TextField(blank=True, verbose_name="审美偏好细节")

    last_updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} 的画像"
