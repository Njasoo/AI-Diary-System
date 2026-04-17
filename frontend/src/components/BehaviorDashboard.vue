<template>
  <div class="dashboard-wrapper">
    <!-- 第一部分：原有的趋势图和画像 -->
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

      <!-- 2. 预测与四维画像 -->
      <el-col :span="9">
        <el-card
          shadow="hover"
          header="🔮 智能行为预测"
          style="margin-bottom: 20px"
          v-loading="trendLoading"
        >
          <div v-if="prediction">
            <el-alert
              :title="'趋势分析：' + prediction"
              :type="prediction === '下滑风险' ? 'warning' : 'success'"
              :description="advice"
              show-icon
              :closable="false"
            />
          </div>
          <el-empty v-else :image-size="40" description="暂无预测" />
        </el-card>

        <el-card
          shadow="hover"
          header="👤 用户四维数字化画像"
          v-loading="insightLoading"
        >
          <el-descriptions :column="1" border>
            <el-descriptions-item label="🧠 思维模式">
              <span class="thinking-text">{{
                thinkingHabits || "写几篇日记让我了解你..."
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

    <!-- 【新增部分】：独立推荐模块 -->
    <el-divider content-position="left">
      <el-icon><MagicStick /></el-icon> AI 个性化生活指引
    </el-divider>

    <!-- 引入独立的推荐卡片组件 -->
    <RecommendCards ref="recommendRef" />
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick } from "vue";
import request from "../api/request";
import * as echarts from "echarts";
// 1. 引入新组件
import RecommendCards from "./RecommendCards.vue";
import { MagicStick } from "@element-plus/icons-vue";

const chartRef = ref(null);
let myChart = null;

// 2. 定义推荐组件的引用
const recommendRef = ref(null);

const trendLoading = ref(false);
const insightLoading = ref(false);
const hasTrendData = ref(false);
const prediction = ref("");
const advice = ref("");

const thinkingHabits = ref("");
const emotionalTone = ref("");
const aestheticPreference = ref("");
const patterns = ref([]);

const fetchData = async () => {
  // --- 触发推荐组件的数据更新 (独立逻辑) ---
  if (recommendRef.value) {
    recommendRef.value.fetchRecommend();
  }

  // --- 请求 1: 趋势数据 ---
  trendLoading.value = true;
  request
    .get("/api/diary/trend/")
    .then((res) => {
      const data = res.data.trend || [];
      prediction.value = res.data.prediction;
      advice.value = res.data.advice;
      hasTrendData.value = data.length >= 2;
      if (hasTrendData.value) {
        nextTick(() => setTimeout(() => renderChart(data), 300));
      }
    })
    .catch((e) => console.error("趋势加载失败", e))
    .finally(() => (trendLoading.value = false));

  // --- 请求 2: 画像洞察 ---
  insightLoading.value = true;
  request
    .get("/api/diary/insight/")
    .then((res) => {
      if (res.data && res.data.persona_report) {
        const r = res.data.persona_report;
        thinkingHabits.value = r.thinking_habits || "";
        emotionalTone.value = r.emotional_tone || "";
        aestheticPreference.value = r.aesthetic_preference || "";
        patterns.value = r.behavior_patterns || [];
      }
    })
    .catch((e) => {
      console.error("画像加载超时或失败", e);
      thinkingHabits.value = "AI 画像生成超时，请稍后手动刷新。";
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
    tooltip: { trigger: "axis" },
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
        symbolSize: 8,
        itemStyle: { color: "#409EFF" },
        lineStyle: { width: 3 },
        areaStyle: { color: "rgba(64, 158, 255, 0.15)" },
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
/* 保持原有样式并增加间距 */
.dashboard-wrapper {
  padding: 10px;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: bold;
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
}
/* 分割线样式 */
.el-divider--horizontal {
  margin: 30px 0 20px 0;
}
</style>
