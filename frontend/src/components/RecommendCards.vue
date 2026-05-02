<!-- frontend/src/components/RecommendCards.vue -->
<template>
  <div class="recommend-section">
    <h3 style="margin-bottom: 15px">
      <el-icon><MagicStick /></el-icon> 今日个性化建议
    </h3>
    <el-row :gutter="15">
      <el-col :span="8" v-for="(item, index) in list" :key="index">
        <el-card shadow="hover" class="recommend-card">
          <template #header>
            <b style="color: #67c23a">{{ item.title }}</b>
          </template>
          <p class="recommend-desc">{{ item.description }}</p>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted } from "vue";
import request from "../api/request";
import { MagicStick } from "@element-plus/icons-vue";

const list = ref([]);

const fetchRecommend = async () => {
  try {
    const res = await request.get("/api/diary/recommend/");
    list.value = res.data.recommendations;
  } catch (e) {
    console.error("建议获取失败");
  }
};

onMounted(fetchRecommend);
defineExpose({ fetchRecommend });
</script>

<style scoped>
.recommend-card {
  height: 180px;
  border-top: 3px solid #67c23a;
}
.recommend-desc {
  font-size: 13px;
  color: #666;
  line-height: 1.6;
}
</style>
