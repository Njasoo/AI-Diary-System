import json
import re
import requests
import traceback
from datetime import datetime, timedelta
from django.utils import timezone
from .models import DiaryEntry, UserProfile
from .ai_services import ai_processor
from .vector_service import vector_db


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
        latest_entry = DiaryEntry.objects.filter(user=user).order_by("-id").first()
        if not latest_entry:
            return None

        profile, _ = UserProfile.objects.get_or_create(user=user)
        if profile.last_analyzed_id == latest_entry.id and profile.portrait_data:
            return profile.portrait_data

        entries = DiaryEntry.objects.filter(user=user).order_by("-created_at")[:7]
        context_data = [
            {"src": e.source, "text": e.content[:100], "sent": e.sentiment_score}
            for e in entries
        ]

        analysis_prompt = f"""
        你是一个心理学专家。分析数据并输出 JSON：
        1. behavior_patterns: 数组(2条)
        2. thinking_habits: 20字内
        3. emotional_tone: 15字内
        4. aesthetic_preference: 20字内
        5. suggestion: 数组(2条)
        数据：{json.dumps(context_data, ensure_ascii=False)}
        """
        try:
            response = ai_processor.llm.invoke(
                [("system", analysis_prompt), ("human", "分析")]
            )
            clean_text = re.sub(
                r"<think>.*?</think>", "", response.content, flags=re.DOTALL
            ).strip()
            json_match = re.search(r"\{.*\}", clean_text, re.DOTALL)
            if json_match:
                res_json = json.loads(json_match.group())
                profile.portrait_data = res_json
                profile.last_analyzed_id = latest_entry.id
                profile.save()
                return res_json
        except:
            return profile.portrait_data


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


profile_service = ProfileService()
weibo_service = WeiboService()
