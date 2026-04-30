<template>
  <el-config-provider :locale="zhCn">
    <!-- 登录注册层 -->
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

    <!-- 主系统界面 -->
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
          <!-- 日记与同步页 -->
          <el-tab-pane name="diary" label="✍️ 时间线">
            <el-row :gutter="25">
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
                    >存入记忆</el-button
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

                  <!-- 新增：事件深度复盘区 -->
                  <div class="event-analysis-box">
                    <p class="text-xs text-gray-400 mb-2">
                      输入关键词（如“毕设”），生成事件深度复盘报告
                    </p>
                    <div class="flex gap-2">
                      <el-input
                        v-model="eventKeyword"
                        placeholder="想要复盘的事件..."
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

              <el-col :span="16">
                <div class="diary-list">
                  <el-empty
                    v-if="diaryList.length === 0"
                    description="暂无记录"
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
                      <b>AI 洞察：</b>{{ item.summary || "分析中..." }}
                    </div>
                  </el-card>
                </div>
              </el-col>
            </el-row>
          </el-tab-pane>

          <!-- 看板页 -->
          <el-tab-pane name="analysis" label="📊 画像看板">
            <BehaviorDashboard ref="dashboardRef" />
          </el-tab-pane>

          <!-- 聊天页 -->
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
                  placeholder="问问过去的事情..."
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

      <!-- 新增：事件深度复盘报告弹窗 -->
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
              <el-card shadow="never" class="timeline-card">
                {{ node.event || node }}
              </el-card>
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
import zhCn from "element-plus/dist/locale/zh-cn.mjs";
import { ElMessage, ElMessageBox, ElLoading } from "element-plus";
import { Delete } from "@element-plus/icons-vue";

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
  dashboardRef = ref(null);
const weiboUid = ref(""),
  syncing = ref(false);

// --- 事件分析状态 ---
const eventKeyword = ref("");
const analyzing = ref(false);
const showEventDialog = ref(false);
const eventReport = ref(null);

// --- 对话状态 ---
const chatQuery = ref(""),
  chatScroll = ref(null);
const chatHistory = ref([{ role: "ai", content: "你好！想聊聊哪段记忆？" }]);

// --- 身份与认证 ---
const handleLogin = async () => {
  try {
    const res = await request.post("/api/token/", loginForm.value);
    localStorage.setItem("access_token", res.data.access);
    localStorage.setItem("username", loginForm.value.username);
    isLoggedIn.value = true;
    currentUser.value = loginForm.value.username;
    fetchDiaryList();
    ElMessage.success("登录成功");
  } catch {
    ElMessage.error("登录失败");
  }
};

const handleRegister = async () => {
  try {
    await request.post("/api/diary/register/", registerForm.value);
    ElMessage.success("注册成功");
    authTab.value = "login";
  } catch {
    ElMessage.error("用户名已存在");
  }
};

const handleLogout = () => {
  localStorage.clear();
  window.location.reload();
};

// --- 核心业务逻辑 ---
const fetchDiaryList = async () => {
  const res = await request.get("/api/diary/list/");
  diaryList.value = res.data;
};

const saveDiary = async () => {
  if (!newContent.value) return;
  const load = ElLoading.service({ text: "AI 深度建模中..." });
  try {
    await request.post("/api/diary/save/", { content: newContent.value });
    newContent.value = "";
    await fetchDiaryList();
    ElMessage.success("已存入记忆");
  } finally {
    load.close();
  }
};

const handleWeiboSync = async () => {
  if (!weiboUid.value) return;
  syncing.value = true;
  const load = ElLoading.service({ text: "正在抓取博文并进行 AI 建模..." });
  try {
    const res = await request.post("/api/diary/weibo/sync/", {
      weibo_uid: weiboUid.value,
    });
    ElMessage.success(res.data.message);
    await fetchDiaryList();
  } catch (err) {
    ElMessage.error("同步失败，请检查网络或UID");
  } finally {
    syncing.value = false;
    load.close();
  }
};

// --- 新增：处理事件复盘分析 ---
const handleEventAnalysis = async () => {
  if (!eventKeyword.value) return ElMessage.warning("请输入关键词");
  analyzing.value = true;
  const load = ElLoading.service({
    text: `正在深度回溯关于“${eventKeyword.value}”的所有记忆点...`,
  });
  try {
    const res = await request.post("/api/diary/event-analysis/", {
      keyword: eventKeyword.value,
    });
    eventReport.value = res.data;
    showEventDialog.value = true;
  } catch (err) {
    ElMessage.error(
      err.response?.data?.error || "分析失败，请确认日记中有相关记录",
    );
  } finally {
    analyzing.value = false;
    load.close();
  }
};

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
  ElMessageBox.confirm("确定抹除这段记忆？")
    .then(async () => {
      await request.delete(`/api/diary/${id}/`);
      fetchDiaryList();
    })
    .catch(() => {});
};

// --- 辅助函数 ---
const handleTabChange = (n) => {
  if (n === "analysis" && dashboardRef.value) dashboardRef.value.fetchData();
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
html,
body {
  margin: 0;
  padding: 0;
}
.login-page {
  height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
  background: linear-gradient(135deg, #667eea, #764ba2);
}
.login-card {
  width: 400px;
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
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}
.diary-list {
  max-height: calc(100vh - 220px);
  overflow-y: auto;
}
.diary-item {
  margin-bottom: 15px;
  border-left: 4px solid #409eff;
}
.item-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}
.item-body {
  background: #f9f9f9;
  padding: 12px;
  border-radius: 6px;
  white-space: pre-wrap;
  color: #333;
  line-height: 1.6;
}
.item-footer {
  font-size: 12px;
  color: #888;
  border-top: 1px dashed #eee;
  padding-top: 8px;
}
.chat-area {
  height: 450px;
  overflow-y: auto;
  background: #fdfdfd;
  padding: 20px;
  border: 1px solid #eee;
  border-radius: 8px;
}
.chat-msg {
  margin-bottom: 15px;
  display: flex;
}
.chat-msg.human {
  justify-content: flex-end;
}
.chat-bubble {
  max-width: 75%;
  padding: 10px 15px;
  border-radius: 10px;
  font-size: 14px;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
}
.human .chat-bubble {
  background: #409eff;
  color: white;
}
.ai .chat-bubble {
  background: white;
  border: 1px solid #ddd;
}

/* 报告弹窗特有样式 */
.event-analysis-box {
  background: #fff5f5;
  padding: 10px;
  border: 1px dashed #f56c6c;
  border-radius: 8px;
  margin-top: 15px;
}
.report-container {
  padding: 0 10px;
}
.report-header {
  background: #f8f9fa;
  padding: 15px;
  border-radius: 8px;
  text-align: center;
  margin-bottom: 20px;
}
.section-title {
  margin: 20px 0 10px 0;
  color: #303133;
}
.report-section {
  margin-bottom: 15px;
}
.item-label {
  font-weight: bold;
  color: #409eff;
  margin-bottom: 5px;
  display: block;
  font-size: 14px;
}
.item-text {
  color: #606266;
  font-size: 14px;
  line-height: 1.6;
  margin: 0;
}
.prediction-highlight {
  background: #f0f9eb;
  padding: 12px;
  border-radius: 6px;
  border-left: 4px solid #67c23a;
  margin-top: 15px;
}
.timeline-card {
  padding: 8px;
  background: #fdfdfd;
  font-size: 13px;
}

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
</style>
