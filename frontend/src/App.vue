<template>
  <el-config-provider :locale="zhCn">
    <!-- 1. 登录注册层 -->
    <div v-if="!isLoggedIn" class="login-page">
      <el-card class="login-card">
        <template #header><h3>🧠 智能行为日记系统</h3></template>
        <el-tabs v-model="authTab" stretch>
          <el-tab-pane label="登录" name="login">
            <el-form
              :model="loginForm"
              label-position="top"
              @submit.prevent="handleLogin"
            >
              <el-input
                v-model="loginForm.username"
                placeholder="用户名"
                class="mb-2"
              />
              <el-input
                v-model="loginForm.password"
                type="password"
                placeholder="密码"
                class="mb-4"
                show-password
              />
              <el-button
                type="primary"
                @click="handleLogin"
                :loading="loading"
                class="w-full"
                >登录</el-button
              >
            </el-form>
          </el-tab-pane>
          <el-tab-pane label="注册" name="register">
            <el-form
              :model="registerForm"
              label-position="top"
              @submit.prevent="handleRegister"
            >
              <el-input
                v-model="registerForm.username"
                placeholder="新用户名"
                class="mb-2"
              />
              <el-input
                v-model="registerForm.password"
                type="password"
                placeholder="设置密码"
                class="mb-4"
                show-password
              />
              <el-button
                type="success"
                @click="handleRegister"
                :loading="loading"
                class="w-full"
                >提交注册</el-button
              >
            </el-form>
          </el-tab-pane>
        </el-tabs>
      </el-card>
    </div>

    <!-- 2. 主系统界面 -->
    <el-container v-else class="main-layout">
      <el-header class="header">
        <div class="logo">🚀 个人智能行为管理中心</div>
        <div class="user-info">
          <el-tag type="success" effect="dark" round>{{ currentUser }}</el-tag>
          <el-button
            link
            @click="handleLogout"
            style="color: white; margin-left: 15px"
            >退出</el-button
          >
        </div>
      </el-header>

      <el-main>
        <el-tabs
          v-model="activeTab"
          type="border-card"
          @tab-change="handleTabChange"
        >
          <!-- 第1页：日记与同步页 -->
          <el-tab-pane name="diary" label="✍️ 记录与时间线">
            <el-row :gutter="25">
              <!-- 左侧：录入与工具 -->
              <el-col :span="8">
                <el-card header="写下记忆">
                  <el-input
                    v-model="newContent"
                    type="textarea"
                    :rows="8"
                    placeholder="今天发生了什么..."
                  />
                  <el-button
                    type="primary"
                    @click="saveDiary"
                    :loading="loading"
                    class="mt-4 w-full"
                    >存入记忆库</el-button
                  >

                  <el-divider>数据集成与分析</el-divider>

                  <!-- 微博同步区 -->
                  <div class="weibo-sync-area">
                    <p class="text-xs text-gray-400 mb-2">
                      同步微博动态作为日记样本
                    </p>
                    <div class="flex gap-2">
                      <el-input
                        v-model="weiboUid"
                        placeholder="输入UID"
                        size="small"
                      />
                      <el-button
                        type="warning"
                        size="small"
                        @click="handleWeiboSync"
                        :loading="syncing"
                        >同步博文</el-button
                      >
                    </div>
                  </div>

                  <!-- 事件深度复盘区 -->
                  <div class="event-analysis-box">
                    <p class="text-xs text-gray-400 mb-2">
                      输入关键词生成全周期复盘报告
                    </p>
                    <div class="flex gap-2">
                      <el-input
                        v-model="eventKeyword"
                        placeholder="想要复盘的关键词..."
                        size="small"
                        @keyup.enter="handleEventAnalysis"
                      />
                      <el-button
                        type="danger"
                        size="small"
                        @click="handleEventAnalysis"
                        :loading="analyzing"
                        >生成报告</el-button
                      >
                    </div>
                  </div>
                </el-card>
              </el-col>

              <!-- 右侧：结构化检索与列表 -->
              <el-col :span="16">
                <!-- 新增：多维搜索过滤栏 -->
                <div class="filter-bar">
                  <el-input
                    v-model="searchQuery"
                    placeholder="搜索日记关键词..."
                    class="search-input"
                    clearable
                    @input="fetchDiaryList"
                    @clear="fetchDiaryList"
                  >
                    <template #prefix
                      ><el-icon><Search /></el-icon
                    ></template>
                  </el-input>
                  <el-select
                    v-model="sourceFilter"
                    placeholder="来源过滤"
                    clearable
                    @change="fetchDiaryList"
                    style="width: 130px"
                  >
                    <el-option label="本地记录" value="manual" />
                    <el-option label="微博同步" value="weibo" />
                  </el-select>
                  <el-button :icon="Refresh" circle @click="refreshList" />
                </div>

                <div class="diary-list">
                  <el-empty
                    v-if="diaryList.length === 0"
                    description="没有找到匹配的日记记录"
                  />
                  <el-card
                    v-for="item in diaryList"
                    :key="item.id"
                    class="diary-item"
                    shadow="hover"
                  >
                    <div class="item-header">
                      <span class="text-bold">{{ item.date }}</span>
                      <div class="flex gap-2">
                        <el-tag
                          :type="item.source === 'weibo' ? 'warning' : 'info'"
                          size="small"
                          effect="dark"
                        >
                          {{
                            item.source === "weibo" ? "微博同步" : "本地记录"
                          }}
                        </el-tag>
                        <el-tag
                          :type="getSentColor(item.sentiment)"
                          size="small"
                          >得分: {{ item.sentiment.toFixed(2) }}</el-tag
                        >
                        <el-button
                          :icon="Delete"
                          type="danger"
                          circle
                          size="small"
                          @click="confirmDelete(item.id)"
                        />
                      </div>
                    </div>
                    <div class="item-body">{{ item.content }}</div>
                    <div class="item-footer">
                      <b>AI 洞察：</b
                      >{{ item.summary || "正在进行智能分析..." }}
                    </div>
                  </el-card>
                </div>
              </el-col>
            </el-row>
          </el-tab-pane>

          <!-- 第2页：画像看板页 -->
          <el-tab-pane name="analysis" label="📊 智能画像中心">
            <BehaviorDashboard ref="dashboardRef" />
          </el-tab-pane>

          <!-- 第3页：知识图谱探索页 -->
          <el-tab-pane name="explore" label="🌐 知识探索">
            <GraphExplorer ref="explorerRef" />
          </el-tab-pane>

          <!-- 第4页：聊天对话页 -->
          <el-tab-pane name="chat" label="🤖 AI 助手">
            <el-card>
              <div class="chat-area" ref="chatScroll">
                <div
                  v-for="(msg, i) in chatHistory"
                  :key="i"
                  :class="['chat-msg', msg.role]"
                >
                  <div class="chat-bubble">{{ msg.content }}</div>
                </div>
              </div>
              <div class="flex gap-2 mt-4">
                <el-input
                  v-model="chatQuery"
                  placeholder="基于知识图谱与历史记录提问..."
                  @keyup.enter="handleChat"
                />
                <el-button type="success" @click="handleChat" :loading="loading"
                  >提问</el-button
                >
              </div>
            </el-card>
          </el-tab-pane>
        </el-tabs>
      </el-main>

      <!-- 事件复盘报告弹窗 -->
      <el-dialog
        v-model="showEventDialog"
        title="📑 个人行为事件复盘报告"
        width="650px"
        destroy-on-close
        center
      >
        <div v-if="eventReport" class="report-container">
          <div class="report-header">
            <el-statistic
              title="预计当前总进度"
              :value="parseProgress(eventReport.progress)"
            >
              <template #suffix>%</template>
            </el-statistic>
          </div>
          <h4 class="section-title">🚩 关键里程碑回顾</h4>
          <el-timeline style="margin-top: 15px; padding-left: 10px">
            <el-timeline-item
              v-for="(node, idx) in eventReport.timeline"
              :key="idx"
              :timestamp="node.date"
              color="#409EFF"
              placement="top"
            >
              <el-card shadow="never" class="timeline-card">{{
                node.event || node
              }}</el-card>
            </el-timeline-item>
          </el-timeline>
          <el-divider />
          <div class="report-section">
            <div class="item-label">🎭 心理压力与情绪轨迹</div>
            <p class="item-text">{{ eventReport.emotional_arc }}</p>
          </div>
          <div class="report-section">
            <div class="item-label">🔄 态度演变分析</div>
            <p class="item-text">{{ eventReport.attitude_shift }}</p>
          </div>
          <div class="prediction-highlight">
            <div class="item-label" style="color: #67c23a">
              ⏳ 完工预测与行动建议
            </div>
            <p class="item-text">{{ eventReport.prediction }}</p>
          </div>
        </div>
        <template #footer>
          <el-button type="primary" @click="showEventDialog = false"
            >确 认</el-button
          >
        </template>
      </el-dialog>
    </el-container>
  </el-config-provider>
</template>

<script setup>
import { ref, onMounted, nextTick } from "vue";
import request from "./api/request";
import BehaviorDashboard from "./components/BehaviorDashboard.vue";
import GraphExplorer from "./components/GraphExplorer.vue";
import zhCn from "element-plus/dist/locale/zh-cn.mjs";
import { ElMessage, ElMessageBox, ElLoading } from "element-plus";
import { Delete, Search, Refresh } from "@element-plus/icons-vue";

// --- 状态控制 ---
const isLoggedIn = ref(false),
  currentUser = ref(""),
  authTab = ref("login"),
  activeTab = ref("diary"),
  loading = ref(false);
const loginForm = ref({ username: "", password: "" }),
  registerForm = ref({ username: "", password: "" });
const newContent = ref(""),
  diaryList = ref([]),
  dashboardRef = ref(null),
  explorerRef = ref(null);
const weiboUid = ref(""),
  syncing = ref(false);

// --- 搜索与过滤状态 ---
const searchQuery = ref("");
const sourceFilter = ref("");

// --- 事件分析状态 ---
const eventKeyword = ref(""),
  analyzing = ref(false),
  showEventDialog = ref(false),
  eventReport = ref(null);

// --- 对话状态 ---
const chatQuery = ref(""),
  chatScroll = ref(null);
const chatHistory = ref([
  {
    role: "ai",
    content: "你好！我是具备知识图谱推理能力的 AI 助手。想聊聊你的哪段经历？",
  },
]);

// --- 逻辑函数：身份认证 ---
const handleLogin = async () => {
  try {
    const res = await request.post("/api/token/", loginForm.value);
    localStorage.setItem("access_token", res.data.access);
    localStorage.setItem("username", loginForm.value.username);
    isLoggedIn.value = true;
    currentUser.value = loginForm.value.username;
    fetchDiaryList();
    ElMessage.success("登录成功，欢迎使用系统");
  } catch {
    ElMessage.error("登录失败，请检查账号名或密码");
  }
};

const handleRegister = async () => {
  try {
    await request.post("/api/diary/register/", registerForm.value);
    ElMessage.success("注册成功，请使用新账号登录");
    authTab.value = "login";
  } catch {
    ElMessage.error("用户名已存在");
  }
};

const handleLogout = () => {
  localStorage.clear();
  window.location.reload();
};

// --- 逻辑函数：日记管理与多维检索 ---
const fetchDiaryList = async () => {
  try {
    const res = await request.get("/api/diary/list/", {
      params: {
        keyword: searchQuery.value,
        source: sourceFilter.value,
      },
    });
    diaryList.value = res.data;
  } catch (err) {
    console.error("加载列表失败", err);
  }
};

const refreshList = () => {
  searchQuery.value = "";
  sourceFilter.value = "";
  fetchDiaryList();
};

const saveDiary = async () => {
  if (!newContent.value) return;
  const load = ElLoading.service({ text: "AI 语义增强与因果逻辑抽取中..." });
  try {
    await request.post("/api/diary/save/", { content: newContent.value });
    newContent.value = "";
    await fetchDiaryList();
    ElMessage.success("已存入记忆并成功构建时序知识图谱");
  } finally {
    load.close();
  }
};

const handleWeiboSync = async () => {
  if (!weiboUid.value) return;
  syncing.value = true;
  const load = ElLoading.service({
    text: "正在抓取外部社交数据并执行对齐算法...",
  });
  try {
    const res = await request.post("/api/diary/weibo/sync/", {
      weibo_uid: weiboUid.value,
    });
    ElMessage.success(res.data.message);
    await fetchDiaryList();
  } catch {
    ElMessage.error("同步失败，请检查UID有效性");
  } finally {
    syncing.value = false;
    load.close();
  }
};

// --- 逻辑函数：事件深度分析 ---
const handleEventAnalysis = async () => {
  if (!eventKeyword.value) return ElMessage.warning("请输入关键词");
  analyzing.value = true;
  const load = ElLoading.service({
    text: `正在深度回溯关于“${eventKeyword.value}”的纵向演化路径...`,
  });
  try {
    const res = await request.post("/api/diary/event-analysis/", {
      keyword: eventKeyword.value,
    });
    eventReport.value = res.data;
    showEventDialog.value = true;
  } catch {
    ElMessage.error("分析失败，未能在图谱中找到足够的事件链条");
  } finally {
    analyzing.value = false;
    load.close();
  }
};

// --- 逻辑函数：RAG 对话 ---
const handleChat = async () => {
  if (!chatQuery.value) return;
  const q = chatQuery.value;
  chatHistory.value.push({ role: "human", content: q });
  chatQuery.value = "";
  loading.value = true;
  try {
    const res = await request.post("/api/diary/chat/", { query: q });
    chatHistory.value.push({ role: "ai", content: res.data.answer });
    await nextTick();
    chatScroll.value.scrollTop = chatScroll.value.scrollHeight;
  } finally {
    loading.value = false;
  }
};

const confirmDelete = (id) => {
  ElMessageBox.confirm("确定永久抹除这段记忆？这会同步删除知识图谱中的关联边。")
    .then(async () => {
      await request.delete(`/api/diary/${id}/`);
      fetchDiaryList();
    })
    .catch(() => {});
};

// --- 辅助函数与生命周期 ---
const handleTabChange = (name) => {
  if (name === "analysis" && dashboardRef.value) dashboardRef.value.fetchData();
  if (name === "explore" && explorerRef.value) {
    nextTick(() => {
      setTimeout(() => {
        explorerRef.value.fetchFullGraph();
      }, 300);
    });
  }
};
const safeParse = (s) => {
  try {
    return JSON.parse(s);
  } catch {
    return [];
  }
};
const getSentColor = (s) =>
  s > 0.3 ? "success" : s < -0.3 ? "danger" : "info";
const parseProgress = (str) => {
  if (!str) return 0;
  const num = str.toString().match(/\d+/);
  return num ? parseInt(num[0]) : 0;
};

onMounted(() => {
  const token = localStorage.getItem("access_token");
  if (token) {
    isLoggedIn.value = true;
    currentUser.value = localStorage.getItem("username");
    fetchDiaryList();
  }
});
</script>

<style>
/* 核心布局与样式 */
html,
body {
  margin: 0;
  padding: 0;
  font-family: "Inter", "Helvetica Neue", Arial, sans-serif;
}
.login-page {
  height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
  background: linear-gradient(135deg, #1e3c72, #2a5298);
}
.login-card {
  width: 420px;
  border-radius: 12px;
}
.main-layout {
  height: 100vh;
  background: #f5f7fa;
}
.header {
  background: #409eff;
  color: white;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 20px;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1);
}
.logo {
  font-size: 18px;
  font-weight: bold;
  letter-spacing: 1px;
}

/* 增强的过滤栏样式 */
.filter-bar {
  margin-bottom: 20px;
  display: flex;
  gap: 12px;
  align-items: center;
  background: #fff;
  padding: 12px;
  border-radius: 8px;
  border: 1px solid #ebeef5;
}
.search-input {
  flex: 1;
}

/* 日记列表 */
.diary-list {
  max-height: calc(100vh - 280px);
  overflow-y: auto;
  padding-right: 5px;
}
.diary-item {
  margin-bottom: 15px;
  border-left: 5px solid #409eff;
  transition: transform 0.2s;
}
.diary-item:hover {
  transform: translateX(5px);
}
.item-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}
.item-body {
  background: #f8f9fb;
  padding: 15px;
  border-radius: 8px;
  white-space: pre-wrap;
  color: #2c3e50;
  line-height: 1.7;
  font-size: 14px;
  border: 1px solid #f0f0f0;
}
.item-footer {
  font-size: 12px;
  color: #7f8c8d;
  border-top: 1px dashed #ecf0f1;
  padding-top: 10px;
  margin-top: 10px;
}

/* 聊天与工具箱 */
.chat-area {
  height: 480px;
  overflow-y: auto;
  background: #fdfdfd;
  padding: 20px;
  border: 1px solid #eee;
  border-radius: 12px;
}
.chat-msg {
  margin-bottom: 18px;
  display: flex;
}
.chat-msg.human {
  justify-content: flex-end;
}
.chat-bubble {
  max-width: 75%;
  padding: 12px 18px;
  border-radius: 12px;
  font-size: 14px;
  box-shadow: 0 4px 6px rgba(0, 0, 0, 0.02);
  line-height: 1.6;
}
.human .chat-bubble {
  background: #409eff;
  color: white;
  border-bottom-right-radius: 2px;
}
.ai .chat-bubble {
  background: #fff;
  border: 1px solid #eef0f2;
  border-bottom-left-radius: 2px;
  color: #34495e;
}

/* 报告样式 */
.event-analysis-box {
  background: #fff5f5;
  padding: 12px;
  border: 1px dashed #f8a3a3;
  border-radius: 8px;
  margin-top: 18px;
}
.report-container {
  padding: 0 10px;
}
.report-header {
  background: #f4f7f9;
  padding: 20px;
  border-radius: 12px;
  text-align: center;
  margin-bottom: 25px;
}
.section-title {
  margin: 25px 0 12px 0;
  color: #2c3e50;
  border-left: 4px solid #409eff;
  padding-left: 10px;
}
.report-section {
  margin-bottom: 18px;
}
.item-label {
  font-weight: bold;
  color: #3498db;
  margin-bottom: 6px;
  display: block;
  font-size: 14px;
}
.item-text {
  color: #52646b;
  font-size: 14px;
  line-height: 1.6;
  margin: 0;
}
.prediction-highlight {
  background: #f0fdf4;
  padding: 15px;
  border-radius: 8px;
  border-left: 5px solid #2ecc71;
  margin-top: 20px;
}
.timeline-card {
  padding: 10px;
  background: #fff;
  border: 1px solid #f0f2f5;
  font-size: 13px;
}

/* 实用工具 */
.w-full {
  width: 100%;
}
.mt-4 {
  margin-top: 15px;
}
.mb-2 {
  margin-bottom: 10px;
}
.mb-4 {
  margin-bottom: 20px;
}
.flex {
  display: flex;
}
.gap-2 {
  gap: 8px;
}
.text-xs {
  font-size: 12px;
}
.text-bold {
  font-weight: bold;
}
</style>
