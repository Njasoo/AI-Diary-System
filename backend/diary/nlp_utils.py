import jieba.posseg as pseg
from snownlp import SnowNLP


class KGProcessor:
    def __init__(self):
        print("正在初始化行为感知 NLP 处理器...")
        list(pseg.cut("系统预热"))

    def get_sentiment(self, text):
        """
        通用逻辑：基于词性权重的概率修正算法
        """
        if not text.strip():
            return 0.0

        # 1. 基础概率 (0~1)
        s = SnowNLP(text)
        raw_prob = s.sentiments

        # 2. 提取语言学特征
        words = list(pseg.cut(text))

        # 统计核心词性
        # a: 形容词, d: 副词, e: 叹词, y: 语气词
        subjective_words = [
            w
            for w, f in words
            if f.startswith("a") or f.startswith("d") or f in ["e", "y"]
        ]
        # n: 名词, v: 动词
        factual_words = [w for w, f in words if f.startswith("n") or f.startswith("v")]

        # 3. 【核心通用逻辑】：计算主观权重 (Confidence)
        # 如果句子里全是名词动词（陈述事实），我们就对 SnowNLP 的结果“极其不信任”
        # 如果句子里出现了形容词，我们才认为情感分有价值
        sub_weight = len(subjective_words) / len(words) if len(words) > 0 else 0

        # 4. 情感中心化
        # x 范围 [-1, 1]
        x = (raw_prob - 0.5) * 2

        # 5. 【数学修正】：线性压缩 + 主观加权
        # 如果没有形容词，sub_weight 是 0，最终得分就是 0。
        # 如果有 1-2 个形容词，sub_weight 会在 0.2~0.4 之间，情感会被保留一部分。
        # 这样“无事”、“下雨”这种纯事实陈述会由于没有形容词而强制归零。
        score = x * sub_weight * 2.0  # 2.0 是增益系数，补偿压缩

        # 6. 逻辑补丁：处理否定词 (不, 没)
        if any(nw in text for nw in ["不", "没", "无", "非", "别"]):
            if score > 0:
                score = -abs(score)  # 强行翻转极性

        # 7. 最终裁定
        final_score = round(max(min(score, 1.0), -1.0), 2)

        # 极小值过滤 (Dead Zone)
        if abs(final_score) < 0.1:
            return 0.0

        return final_score

    def extract_graph_data(self, text):
        words = list(pseg.cut(text))
        entities = []
        behaviors = []
        for word, flag in words:
            if flag in ["nr", "ns", "nt", "nz"]:
                entities.append({"name": word, "label": flag})
            if flag in ["v", "vn"] and len(word) > 1:
                behaviors.append(word)

        return {
            "entities": entities,
            "behaviors": list(set(behaviors)),
            "sentiment_score": self.get_sentiment(text),
        }


kg_processor = KGProcessor()
