from django.db import models
from django.contrib.auth.models import User  # 使用 Django 自带的用户模型
import django.utils.timezone

created_at = models.DateTimeField(
    default=django.utils.timezone.now, verbose_name="创建时间"
)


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

    # 通过微博UID就可以查到对应账号的公开推文
    weibo_uid = models.CharField(max_length=50, blank=True, null=True)
    last_analyzed_id = models.IntegerField(
        null=True, blank=True, verbose_name="最后一次分析的日记ID"
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    # 四维画像数据，存为 JSON 格式方便扩展
    portrait_data = models.JSONField(default=dict, verbose_name="画像多维数据")
    # 认知模式：乐观/悲观归因等
    thinking_pattern = models.TextField(blank=True, verbose_name="思维模式分析")
    # 艺术喜好
    aesthetic_preference = models.TextField(blank=True, verbose_name="审美偏好")

    last_updated = models.DateTimeField(auto_now=True)
