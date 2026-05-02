<template>
  <div class="graph-wrapper" v-loading="loading">
    <div class="graph-header">
      <span class="title">🌐 个人时序知识全景图</span>
      <el-button type="primary" link @click="fetchFullGraph"
        >刷新全景</el-button
      >
    </div>
    <div ref="chartRef" class="graph-canvas"></div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick } from "vue";
import request from "../api/request";
import * as echarts from "echarts";

const chartRef = ref(null);
const loading = ref(false);
let myChart = null;
let resizeObserver = null;

const fetchFullGraph = async () => {
  loading.value = true;
  try {
    const res = await request.get("/api/diary/graph-search/", {
      params: { keyword: "" },
    });
    // 给 DOM 渲染留一点点缓冲
    setTimeout(() => renderGraph(res.data), 100);
  } finally {
    loading.value = false;
  }
};

const renderGraph = (data) => {
  const container = chartRef.value;
  if (!container || container.clientWidth === 0) {
    console.warn("容器尚未准备好");
    return;
  }

  if (myChart) myChart.dispose();
  myChart = echarts.init(chartRef.value);

  const option = {
    tooltip: {
      trigger: "item",
      formatter: (params) =>
        params.dataType === "node"
          ? `实体: ${params.data.name}`
          : `关系: ${params.data.value}`,
    },
    legend: { data: data.categories.map((c) => c.name), top: 10 },
    series: [
      {
        type: "graph",
        layout: "force",
        data: data.nodes,
        links: data.links,
        categories: data.categories,
        roam: true,
        label: { show: true, position: "right", formatter: "{b}" },

        // 【关键：解决排成一线的问题】
        force: {
          initLayout: "circular", // 初始布局为圆形，绝对不会排成直线
          repulsion: 300, // 斥力
          gravity: 0.1, // 向心力
          edgeLength: 120, // 线长
          layoutAnimation: true, // 开启初始动画
        },

        // 【关键：确保线和文字显示】
        lineStyle: {
          color: "source",
          width: 2,
          curveness: 0.2, // 增加弧度，防止重合
          opacity: 0.8,
        },
        edgeLabel: {
          show: true,
          formatter: "{c}", // 显示关系文字
          fontSize: 10,
          color: "#666",
        },
        // 悬停高亮
        emphasis: {
          focus: "adjacency",
          lineStyle: { width: 5, opacity: 1 },
        },
      },
    ],
  };

  myChart.setOption(option);
  setTimeout(() => {
    myChart.resize();
  }, 100);
};

onMounted(() => {
  fetchFullGraph();
  resizeObserver = new ResizeObserver(() => {
    if (myChart) {
      // 延迟 resize，等待 CSS 过渡结束
      setTimeout(() => myChart.resize(), 200);
    }
  });
  if (chartRef.value) resizeObserver.observe(chartRef.value);
});

onUnmounted(() => {
  if (resizeObserver) resizeObserver.disconnect();
  if (myChart) myChart.dispose();
});
defineExpose({
  fetchFullGraph, // 暴露给外部调用
});
</script>

<style scoped>
.graph-wrapper {
  background: #fff;
  padding: 20px;
  border-radius: 12px;
  height: 600px;
  display: flex;
  flex-direction: column;
}
.graph-header {
  margin-bottom: 15px;
  display: flex;
  justify-content: space-between;
}
.graph-canvas {
  flex: 1;
  width: 100%;
  border: 1px solid #f0f0f0;
  border-radius: 8px;
}
</style>
