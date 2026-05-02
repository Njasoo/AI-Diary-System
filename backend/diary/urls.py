from django.urls import path
from .views import (
    RegisterView,
    SaveDiaryView,
    DiaryListView,
    DiaryChatView,
    UserInsightView,
    SentimentTrendView,
    DiaryDetailView,
    WeiboSyncView,
    PersonalizedRecommendView,
    EventProgressView,
    GraphExplorerView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("save/", SaveDiaryView.as_view(), name="save_diary"),
    path("list/", DiaryListView.as_view(), name="diary_list"),
    path("chat/", DiaryChatView.as_view(), name="chat_diary"),
    path("insight/", UserInsightView.as_view(), name="user_insight"),
    path("trend/", SentimentTrendView.as_view(), name="sentiment_trend"),
    path("<int:pk>/", DiaryDetailView.as_view(), name="diary_detail"),
    path("weibo/sync/", WeiboSyncView.as_view(), name="weibo_sync"),
    path("recommend/", PersonalizedRecommendView.as_view(), name="recommend"),
    path("event-analysis/", EventProgressView.as_view(), name="event_analysis"),
    path("graph-search/", GraphExplorerView.as_view(), name="graph_search"),
]
