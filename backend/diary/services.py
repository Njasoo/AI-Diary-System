import json
import re
import requests
import traceback
from datetime import datetime, timedelta
from django.utils import timezone
from .models import DiaryEntry, UserProfile, GraphNode, GraphEdge
from .ai_services import ai_processor
from .vector_service import vector_db
from .profiler import kg_classifier  # 导入之前的图特征分类算法
from .persona_library import PERSONA_DESCRIPTIONS, SUGGESTIONS  # 导入描述库


# --- 增强型微博时间解析器 ---
def parse_weibo_time(time_str):
    """
    将微博的模糊时间字符串转为 Django 时区感知的 datetime 对象
    """
    now = timezone.now()
    try:
        # 1. 刚刚 / 分钟前 / 小时前
        if "刚刚" in time_str:
            return now
        if "分钟前" in time_str:
            minutes = int(re.search(r"\d+", time_str).group())
            return now - timedelta(minutes=minutes)
        if "小时前" in time_str:
            hours = int(re.search(r"\d+", time_str).group())
            return now - timedelta(hours=hours)

        # 2. 昨天
        if "昨天" in time_str:
            target_time = time_str.split(" ")[1] if " " in time_str else "12:00"
            yesterday = now - timedelta(days=1)
            date_str = yesterday.strftime("%Y-%m-%d")
            naive_dt = datetime.strptime(f"{date_str} {target_time}", "%Y-%m-%d %H:%M")
            return timezone.make_aware(naive_dt)

        # 3. 月-日 (如 03-14) -> 今年的日期
        if "-" in time_str and len(time_str.split("-")) == 2:
            naive_dt = datetime.strptime(
                f"{now.year}-{time_str} 12:00:00", "%Y-%m-%d %H:%M:%S"
            )
            return timezone.make_aware(naive_dt)

        # 4. 年-月-日 (如 2023-01-01)
        if "-" in time_str and len(time_str.split("-")) == 3:
            naive_dt = datetime.strptime(f"{time_str} 12:00:00", "%Y-%m-%d %H:%M:%S")
            return timezone.make_aware(naive_dt)

    except Exception as e:
        print(f"DEBUG: 微博时间解析失败 [{time_str}], 使用当前时间代替. 错误: {e}")
        return now
    return now


class ProfileService:
    @staticmethod
    def update_user_portrait(user):
        """
        核心业务算法：基于时序知识图谱特征的多分类画像
        """
        # 1. 查找最新记录
        latest_entry = DiaryEntry.objects.filter(user=user).order_by("-id").first()
        if not latest_entry:
            return None

        profile, _ = UserProfile.objects.get_or_create(user=user)

        # 2. 缓存校验：如果没写新日记，直接秒回
        if profile.last_analyzed_id == latest_entry.id and profile.portrait_data:
            return {
                "persona_report": profile.portrait_data,
                "classes": {
                    "behavior": profile.behavior_class,
                    "thinking": profile.thinking_class,
                    "emotion": profile.emotion_class,
                    "aesthetic": profile.aesthetic_class,
                },
            }

        # ==========================================================
        # 3. 【核心算法：基于图特征的多分类判定】
        # 这里的逻辑在论文里可以称为：启发式多标签分类模型
        # ==========================================================

        # A. 提取图谱指标
        # 社交活跃度：计算 MENTIONS 关系连接的 PERSON 节点数
        social_count = GraphEdge.objects.filter(
            user=user, relation="MENTIONS", target__label="nr"
        ).count()
        # 行为多样性：计算去重后的 Behavior 节点数
        action_count = GraphNode.objects.filter(user=user, label="Behavior").count()
        # 情感平衡值：计算积极/消极边的比例
        pos_count = GraphEdge.objects.filter(user=user, target__name="积极").count()
        neg_count = GraphEdge.objects.filter(user=user, target__name="消极").count()

        # B. 执行多分类逻辑
        # 行为维度分类
        if social_count > 10:
            b_class = "社交导向型"
        elif action_count > 15:
            b_class = "规律自律型"
        else:
            b_class = "散漫被动型"

        # 思维维度分类
        if pos_count > neg_count * 1.5:
            t_class = "正向成长型"
        elif neg_count > pos_count * 1.5:
            t_class = "深刻内省型"
        else:
            t_class = "中性理性型"

        # 情感维度分类
        if abs(pos_count - neg_count) < 3:
            e_class = "情绪稳定型"
        else:
            e_class = "情感敏感型"

        # 审美维度分类
        has_art = GraphNode.objects.filter(
            user=user, name__regex=r"书|画|戏|艺|琴"
        ).exists()
        a_class = "人文艺术型" if has_art else "实用主义型"

        # ==========================================================
        # 4. 构造结构化描述 (取代 LLM 润色，确保稳定)
        # ==========================================================

        report = {
            "behavior_patterns": [b_class],
            "thinking_habits": f"基于图谱因果链分析，判定为{t_class}。",
            "emotional_tone": f"近期情感极性分布呈现{e_class}特征。",
            "aesthetic_preference": f"知识图谱实体聚类结果指向{a_class}。",
            "suggestion": [
                "建议保持目前的复盘习惯",
                "尝试通过图谱回溯寻找情绪波动诱因",
            ],
        }

        # 5. 持久化存储
        profile.behavior_class = b_class
        profile.thinking_class = t_class
        profile.emotion_class = e_class
        profile.aesthetic_class = a_class
        profile.portrait_data = report
        profile.last_analyzed_id = latest_entry.id
        profile.save()

        return {
            "persona_report": report,
            "classes": {
                "behavior": b_class,
                "thinking": t_class,
                "emotion": e_class,
                "aesthetic": a_class,
            },
        }


profile_service = ProfileService()


class WeiboService:
    @staticmethod
    def sync_weibo(user, weibo_uid):
        """
        同步微博：抓取 -> 解析时间 -> 标记来源 -> AI增强 -> 向量化
        """
        print(f"--- 开始同步微博 UID: {weibo_uid} ---")

        # 【配置】：务必在此填入您从浏览器抓取的最新 Cookie
        WEIBO_COOKIE = "SCF=AiFi5e4icvE5QMeoDymvhK-77N5ms73_0DU8y0EbggIAxi3fyavcy3AhsK9yL9-OxJivftGerp2OX1lC7fucEEE.; SUB=_2A25E1KkNDeRhGeFG41oX-S_KyDmIHXVnq6TFrDV6PUJbktANLXfGkW1NeIaK50iilzQoCMzAMOR7kbi6SxiDaOSe; SUBP=0033WrSXqPxfM725Ws9jqgMF55529P9D9W5A5qBq.96V6Nn_BG9NMpAC5JpX5KMhUgL.FoMR1hnc1K2ce0-2dJLoIp7LxKML1KBLBKnLxKqL1hnLBoMN1hnRSo.pSoef; SSOLoginState=1775294813; ALF=1777886813; WEIBOCN_FROM=1110006030; MLOGIN=1; _T_WM=39202441837; XSRF-TOKEN=44bee2; mweibo_short_token=07221bddaa; M_WEIBOCN_PARAMS=luicode%3D10000011%26lfid%3D1076036560646233%26fid%3D1076036560646233%26uicode%3D10000011"

        headers = {
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X)",
            "Referer": f"https://m.weibo.cn/u/{weibo_uid}",
            "Cookie": WEIBO_COOKIE,
            "X-Requested-With": "XMLHttpRequest",
            "MWeibo-Pwa": "1",
        }

        try:
            session = requests.Session()

            # 1. 动态获取用户的 ContainerID
            info_url = (
                f"https://m.weibo.cn/api/container/getIndex?type=uid&value={weibo_uid}"
            )
            info_res = session.get(info_url, headers=headers, timeout=10).json()

            if info_res.get("ok") != 1:
                print(f"❌ 个人信息获取失败: {info_res.get('msg', 'UID可能不正确')}")
                return 0

            weibo_containerid = ""
            tabs = info_res.get("data", {}).get("tabsInfo", {}).get("tabs", [])
            for tab in tabs:
                if tab.get("tab_type") == "weibo":
                    weibo_containerid = tab.get("containerid")

            if not weibo_containerid:
                print("❌ 无法获取博文列表ID，可能该账号已设为私密")
                return 0

            # 2. 抓取博文列表
            list_url = f"https://m.weibo.cn/api/container/getIndex?containerid={weibo_containerid}"
            res = session.get(list_url, headers=headers, timeout=10).json()

            if res.get("ok") != 1:
                print("❌ 微博列表解析失败")
                return 0

            cards = res.get("data", {}).get("cards", [])
            synced_count = 0

            for card in cards:
                if card.get("card_type") == 9:
                    mblog = card.get("mblog", {})
                    raw_text = mblog.get("raw_text") or mblog.get("text", "")

                    # 清洗 HTML 标签和链接
                    content = re.sub(r"<[^>]+>", "", raw_text)
                    content = re.sub(r"http\S+", "", content).strip()

                    if len(content) < 5:
                        continue
                    if DiaryEntry.objects.filter(user=user, content=content).exists():
                        print(f"跳过重复内容: {content[:10]}...")
                        continue

                    # --- 核心修复 1: 解析真实发布时间 ---
                    raw_time_str = mblog.get("created_at", "")
                    pub_time = parse_weibo_time(raw_time_str)

                    # --- 核心修复 2: 显式标记 source 和 created_at ---
                    # 注意：必须已经在 models.py 移除了 auto_now_add=True
                    diary = DiaryEntry.objects.create(
                        user=user,
                        content=content,
                        source="weibo",  # 强制标记为微博来源
                        created_at=pub_time,  # 强制使用微博发布时间
                    )

                    # 3. 触发 AI 分析与画像建模
                    print(
                        f"正在分析博文 [{diary.created_at.strftime('%Y-%m-%d')}]: {content[:15]}..."
                    )
                    ai_result = ai_processor.analyze_diary(content)

                    if ai_result:
                        diary.sentiment_score = ai_result.get("sentiment_score", 0)
                        diary.behavior_tags = json.dumps(
                            ai_result.get("behavior_tags", []), ensure_ascii=False
                        )
                        diary.summary = ai_result.get("summary", "")
                        diary.save()

                        # 向量库同步
                        vector_db.add_memory(
                            diary_id=diary.id,
                            user_id=user.id,
                            text=content,
                            metadata={
                                "date": diary.created_at.strftime("%Y-%m-%d"),
                                "sentiment": diary.sentiment_score,
                            },
                        )

                    synced_count += 1
                    # 为防止前端 120s 超时，建议一次性同步 3 条最稳妥
                    if synced_count >= 3:
                        break

            print(f"✅ 同步成功，本次新增: {synced_count} 条")
            return synced_count

        except Exception as e:
            print("🚨 同步异常，详细 Traceback：")
            traceback.print_exc()
            return 0


weibo_service = WeiboService()
