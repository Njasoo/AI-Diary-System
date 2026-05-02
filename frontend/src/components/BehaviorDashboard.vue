<template>
  <div class="dashboard-wrapper">
    <el-row :gutter="20">
      <!-- 1. 情感走势图 -->
      <el-col :span="15">
        <el-card shadow="hover" v-loading="trendLoading">
          <template #header>
            <div class="card-header">
              <span>📈 情感极性波动走势</span>
              <el-button link type="primary" @click="fetchData"
                >手动刷新</el-button
              >
            </div>
          </template>
          <div style="height: 400px; width: 100%; position: relative">
            <div
              v-show="hasTrendData"
              ref="chartRef"
              style="height: 100%; width: 100%"
            ></div>
            <el-empty
              v-if="!hasTrendData && !trendLoading"
              description="记录 2 条以上日记开启趋势图"
            />
          </div>
        </el-card>
      </el-col>

      <!-- 2. 预测、干预与四维画像 -->
      <el-col :span="9">
        <!-- 核心：行为风险主动干预卡片 (对应导师需求) -->
        <el-card
          shadow="hover"
          header="🔮 行为风险干预建议"
          :class="[
            'intervention-card',
            riskLevel === 'high' ? 'risk-high' : 'risk-low',
          ]"
          v-loading="trendLoading"
        >
          <div v-if="prediction" class="prediction-content">
            <div class="status-title">
              <el-icon v-if="riskLevel === 'high'"><WarningFilled /></el-icon>
              <el-icon v-else><SuccessFilled /></el-icon>
              <span style="margin-left: 8px">{{ prediction }}</span>
            </div>
            <p class="advice-detail">{{ advice }}</p>
            <div v-if="riskLevel === 'high'" class="push-notice">
              <el-tag size="small" type="danger" effect="plain"
                >系统建议：参考下方个性化指引进行调节</el-tag
              >
            </div>
          </div>
          <el-empty v-else :image-size="40" description="暂无预测数据" />
        </el-card>

        <!-- 四维数字化画像展示 -->
        <el-card
          shadow="hover"
          header="👤 用户四维数字化画像"
          v-loading="insightLoading"
          style="margin-top: 20px"
        >
          <el-descriptions :column="1" border>
            <el-descriptions-item label="🧠 思维模式">
              <span class="thinking-text">{{
                thinkingHabits || "数据积攒中..."
              }}</span>
            </el-descriptions-item>

            <el-descriptions-item label="🎭 情感底色">
              <span class="thinking-text">{{
                emotionalTone || "分析中..."
              }}</span>
            </el-descriptions-item>

            <el-descriptions-item label="🎨 审美倾向">
              <span class="thinking-text">{{
                aestheticPreference || "分析中..."
              }}</span>
            </el-descriptions-item>

            <el-descriptions-item label="🏃 核心行为">
              <div v-if="patterns.length > 0" class="tag-container">
                <el-tag
                  v-for="p in patterns"
                  :key="p"
                  effect="plain"
                  class="behavior-tag"
                  >{{ p }}</el-tag
                >
              </div>
              <span v-else style="color: #999; font-size: 12px">暂无标签</span>
            </el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>
    </el-row>

    <!-- 3. 独立推荐模块：外接互联网内容推送的体现 -->
    <el-divider content-position="left">
      <el-icon><MagicStick /></el-icon> AI 个性化生活指引
    </el-divider>

    <RecommendCards ref="recommendRef" />
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick } from "vue";
import request from "../api/request";
import * as echarts from "echarts";
import RecommendCards from "./RecommendCards.vue";
import {
  MagicStick,
  WarningFilled,
  SuccessFilled,
} from "@element-plus/icons-vue";

const chartRef = ref(null);
let myChart = null;
const recommendRef = ref(null);

const trendLoading = ref(false);
const insightLoading = ref(false);
const hasTrendData = ref(false);

const prediction = ref("");
const advice = ref("");
const riskLevel = ref("low"); // 新增：风险等级控制颜色

// 画像四维数据
const thinkingHabits = ref("");
const emotionalTone = ref("");
const aestheticPreference = ref("");
const patterns = ref([]);

const fetchData = async () => {
  // 触发推荐卡片刷新
  if (recommendRef.value) {
    recommendRef.value.fetchRecommend();
  }

  // --- 请求 1: 趋势与预测 (后端建议加入指数平滑逻辑) ---
  trendLoading.value = true;
  request
    .get("/api/diary/trend/")
    .then((res) => {
      const data = res.data.trend || [];
      prediction.value = res.data.prediction;
      advice.value = res.data.advice;
      riskLevel.value = res.data.risk_level || "low";
      hasTrendData.value = data.length >= 2;

      if (hasTrendData.value) {
        nextTick(() => {
          setTimeout(() => renderChart(data), 300);
        });
      }
    })
    .catch((e) => console.error("趋势数据加载失败", e))
    .finally(() => (trendLoading.value = false));

  // --- 请求 2: 画像洞察 ---
  insightLoading.value = true;
  request
    .get("/api/diary/insight/")
    .then((res) => {
      if (res.data && res.data.persona_report) {
        const r = res.data.persona_report;
        thinkingHabits.value = r.thinking_habits;
        emotionalTone.value = r.emotional_tone;
        aestheticPreference.value = r.aesthetic_preference;
        patterns.value = r.behavior_patterns || [];
      }
    })
    .catch((e) => {
      console.error("画像加载失败", e);
      thinkingHabits.value = "加载异常";
    })
    .finally(() => (insightLoading.value = false));
};

const renderChart = (data) => {
  const container = chartRef.value;
  if (!container || container.clientWidth === 0) return;
  if (myChart) myChart.dispose();

  myChart = echarts.init(container);
  const option = {
    grid: {
      left: "5%",
      right: "5%",
      bottom: "10%",
      top: "10%",
      containLabel: true,
    },
    tooltip: {
      trigger: "axis",
      formatter: "{b} <br/> 情感值: {c}",
    },
    xAxis: {
      type: "category",
      data: data.map((d) => d.date),
      axisLabel: { color: "#999" },
    },
    yAxis: {
      type: "value",
      min: -1,
      max: 1,
      splitLine: { lineStyle: { type: "dashed", color: "#f0f0f0" } },
    },
    series: [
      {
        name: "情感得分",
        data: data.map((d) => d.score),
        type: "line",
        smooth: true,
        symbolSize: 10,
        itemStyle: { color: "#409EFF" },
        lineStyle: { width: 3 },
        areaStyle: { color: "rgba(64, 158, 255, 0.1)" },
      },
    ],
  };
  myChart.setOption(option, true);
};

const handleResize = () => myChart && myChart.resize();

onMounted(() => {
  fetchData();
  window.addEventListener("resize", handleResize);
});

onUnmounted(() => {
  window.removeEventListener("resize", handleResize);
  if (myChart) myChart.dispose();
});

defineExpose({ fetchData });
</script>

<style scoped>
.dashboard-wrapper {
  padding: 10px;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: bold;
}

/* 行为预测卡片特有样式 */
.intervention-card {
  transition: all 0.3s;
}
.risk-high {
  border-top: 4px solid #f56c6c;
  background-color: #fef0f0;
}
.risk-low {
  border-top: 4px solid #67c23a;
}

.status-title {
  font-weight: bold;
  font-size: 16px;
  display: flex;
  align-items: center;
  margin-bottom: 12px;
}
.risk-high .status-title {
  color: #f56c6c;
}
.risk-low .status-title {
  color: #67c23a;
}

.advice-detail {
  font-size: 14px;
  line-height: 1.6;
  color: #606266;
  margin-bottom: 10px;
}
.push-notice {
  margin-top: 10px;
}

.thinking-text {
  font-size: 13px;
  color: #606266;
  line-height: 1.6;
}
.tag-container {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
.behavior-tag {
  border-radius: 4px;
}

:deep(.el-descriptions__label) {
  width: 100px;
  font-weight: bold;
  background-color: #fafafa;
}
.el-divider--horizontal {
  margin: 30px 0 20px 0;
}
</style>
