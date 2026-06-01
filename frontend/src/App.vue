<template>
  <el-container style="height: 100vh">
    <el-header style="display: flex; align-items: center; justify-content: space-between; background: #1a1a2e; color: white;">
      <div style="display: flex; align-items: center; gap: 20px;">
        <h2 style="margin: 0; cursor: pointer" @click="$router.push('/')">BT Downloader</h2>
        <el-menu mode="horizontal" background-color="#1a1a2e" text-color="#fff" active-text-color="#409eff" router>
          <el-menu-item index="/">Tasks</el-menu-item>
          <el-menu-item index="/settings">Settings</el-menu-item>
        </el-menu>
      </div>
      <div style="display: flex; align-items: center; gap: 10px;">
        <span style="color: #67c23a">↓ {{ formatSpeed(globalStats.download_rate) }}</span>
        <span style="color: #e6a23c">↑ {{ formatSpeed(globalStats.upload_rate) }}</span>
      </div>
    </el-header>
    <el-main>
      <router-view />
    </el-main>
  </el-container>
</template>

<script setup>
import { reactive, onMounted, onUnmounted } from 'vue'
import { createTaskWebSocket } from './api'

const globalStats = reactive({ download_rate: 0, upload_rate: 0, active_tasks: 0, total_tasks: 0 })
let ws = null

function formatSpeed(bps) {
  if (!bps) return '0 B/s'
  if (bps < 1024) return bps + ' B/s'
  if (bps < 1048576) return (bps / 1024).toFixed(1) + ' KB/s'
  return (bps / 1048576).toFixed(2) + ' MB/s'
}

onMounted(() => {
  ws = createTaskWebSocket((data) => {
    if (data.type === 'task_update' && data.tasks) {
      const rates = data.tasks.reduce((acc, t) => ({
        dl: acc.dl + t.download_rate,
        ul: acc.ul + t.upload_rate,
      }), { dl: 0, ul: 0 })
      globalStats.download_rate = rates.dl
      globalStats.upload_rate = rates.ul
      globalStats.active_tasks = data.tasks.filter(t => t.state === 'downloading').length
      globalStats.total_tasks = data.tasks.length
    }
  })
})

onUnmounted(() => { if (ws) ws.close() })
</script>

<style>
body { margin: 0; font-family: sans-serif; }
</style>
