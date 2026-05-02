import requests
import time
import re

# ================= 配置信息 =================
API_URL = "http://127.0.0.1:8000/api/diary/save/"
# 必须先在页面注册 luxun 账号并登录，从控制台 F12 的 Network 找一个请求，复制 Authorization 头的内容
TOKEN = "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzc3NzIyNTg0LCJpYXQiOjE3Nzc2MzYxODQsImp0aSI6IjhmOTQ4NGM5NzZkZjQzMDJhYTVjMzBkNzQxNjFiNzk2IiwidXNlcl9pZCI6IjMifQ.D14n74BVgGGMoK-Elasz8WC_VXcs9mcRN5LhHAortRw"

# 1931年正月（1月）的基础年份和月份
YEAR = 1931
MONTH = 1


def chinese_to_day(text):
    """
    解析鲁迅日记开头的中文日期
    例如: '一日昙' -> 1, '十一日星期' -> 11, '三十一日昙' -> 31
    """
    # 提取“日”字前面的中文数字
    match = re.search(r"^([一二三四五六七八九十]+)日", text)
    if not match:
        return None

    cn_num = match.group(1)

    # 简单的中文数字转阿拉伯数字逻辑 (针对1-31)
    mapping = {
        "一": 1,
        "二": 2,
        "三": 3,
        "四": 4,
        "五": 5,
        "六": 6,
        "七": 7,
        "八": 8,
        "九": 9,
        "十": 10,
    }

    if len(cn_num) == 1:  # 一 -> 1
        return mapping[cn_num]
    if cn_num == "十":  # 十 -> 10
        return 10
    if cn_num.startswith("十"):  # 十一 -> 11
        return 10 + mapping[cn_num[1]]
    if cn_num.endswith("十"):  # 二十 -> 20
        if cn_num == "二十":
            return 20
        if cn_num == "三十":
            return 30
    if "二十" in cn_num:  # 二十一 -> 21
        return 20 + mapping[cn_num[-1]]
    if "三十" in cn_num:  # 三十一 -> 31
        return 30 + mapping[cn_num[-1]]
    return None


def import_luxun_diaries(raw_text):
    headers = {"Authorization": TOKEN, "Content-Type": "application/json"}

    # 按行分割
    lines = [line.strip() for line in raw_text.split("\n") if line.strip()]

    print(f"检测到 {len(lines)} 篇鲁迅日记记录，准备导入...")

    for i, content in enumerate(lines):
        # 1. 解析日期
        day = chinese_to_day(content)
        if day is None:
            print(f"第 {i+1} 行日期解析失败，跳过: {content[:10]}")
            continue

        # 构造标准日期格式 1931-01-XX
        simulated_date = f"{YEAR}-{MONTH:02d}-{day:02d} 12:00:00"

        data = {"content": content, "custom_date": simulated_date}

        # 2. 发送请求
        try:
            print(f"正在导入 [{simulated_date}] ...")
            response = requests.post(API_URL, json=data, headers=headers)

            if response.status_code == 200:
                # 打印 AI 分析出的情感分，看看鲁迅那天心情如何
                ai_res = response.json().get("ai_analysis")
                sentiment = ai_res.get("sentiment_score") if ai_res else "无"
                print(f"✅ 成功！AI评分: {sentiment}")
            else:
                print(f"❌ 失败 {simulated_date}: {response.text}")

            # 3. 频率限制：鲁迅日记文字虽然少，但我们要等 AI 生成画像数据
            # 建议 5 秒，防止你的 SiliconFlow 账号被封禁
            time.sleep(5)

        except Exception as e:
            print(f"请求发生异常: {e}")


if __name__ == "__main__":
    # 这里直接放入你给我的文本（也可以读取文件）
    luxun_text = """
    一日昙。无事。
    二日晴。无事。
    三日昙。上午得宋崇义信片。得高侨医生信片。得储元熹信。下午三弟及蕴如来。夜小雨。
    四日星期。昙，午后晴。下午理发。
    五日昙。上午同广平携海婴往平井博士寓诊。得母亲信，去年十二月二十九日发。往内山书店买关于绘画之书二本，其直九元。下午小雨。夜大风。
    六日昙。午后得季志仁信并《插画家传》五本，D.Wa-pler木刻三枚一帖，其值共三十一元，去年十二月八日发。得诗荃信式封，去年十二月六日及十六日发。寄三弟信。
    七日昙。夜寄母亲信。寄靖华信。往东亚食堂饭。
    八日昙。上午收编辑费三百，去年十月分。复季志仁信。午后雨。往仁济堂为海婴买药。往内山书店买《诗と诗论》(十)一本，三元。晚三弟来。得紫佩信，三日发。夜风。
    九日雨雪而风，下午霁。复紫佩信。复诗荃信。夜又雨雪。
    十日晴，冷，下午微雷。晚明日书店招饮于都益处，不赴。
    十一日星期。昙，冷。晚三弟来，留之夜饭。
    十二日晴。晚平甫及密斯冯来，并赠新会橙四枚。
    十三日晴，冷。上午内山书店送来《葛饰北》一本，二十元。
    十四日晴。下午得诗荃信，去年十二月二十二日发。
    十五日晴。上午往瀛寰图书公司买书四种六本，共泉三十七元二角。下午金枝来，并赠榧果一合。以Strang之《China's Reise》赠白莽。晚三弟来，留之夜饭，并即还其持来之叶永蓁稿。
    十六日晴。午后往内山书店买《ソ エ----トロCマ之芸术》一本，三元九角。下午山田女士及内山夫人来，并赠海婴玩具麾[摩]托车一辆。
    十七日昙。下午冯梅君来。往内山书店买《昆虫记》(六)一本，二元五角。得母亲信，十一日发。夜蒋径三来
    十八日星期。晴。午前三弟来，留之吃面。下午往内山书店买《大十年之文学》一本，一元六角。晚史沫特列女士偕翻译来。
    十九日晴。午后得诗荃信，去年十二月廿九日发。得世界语学会信。
    二十日晴。上午寄中学生杂志社信，答郑振铎。午后内山书店送来《浮世 僦作集》(第五回)一帖二枚，计直十六元。下午偕广平携海婴并许媪移居花园庄。
    二十一日雨。下午寄季市信。寄杨律师信。
    二十二日昙。上午往内山书店。下午得丛芜信。
    二十三日晴，风。午后得学昭、何穆合照片，巴黎发。寄小峰信。寄紫佩信。晚蒋径三来。
    二十四日昙。晚复丛芜信。雨。
    二十五日星期。雨。上午收《自然界》稿费三十六元。
    二十六日风，雪。下午收诗荃所寄《弗兰孚德日报》一卷。
    二十七日雨雪，上午晴。中美图书公司送来书一本，直八元三角。
    二十八日昙，冷。午后收诗荃所寄《弗兰孚德日报》三封。下午往内山书店买风景及静物画选集各一本，每本直一元七角。晚付花园庄泉百五十。
    二十九日晴，夜小雨。无事。
    三十日雨。下午收靖华所寄《平静的顿河》第二卷一本。寄母亲信。寄诗荃信。夜往陆羽居吃面。内山及其夫人来。
    三十一日昙。午后往内山书店，得川上澄生所刻《伊苏普物语囝》第一回分八枚，又第二回分七枚，《浮世 大成》第六卷一本，共泉九元六角。夜雨。
    """

    import_luxun_diaries(luxun_text)
