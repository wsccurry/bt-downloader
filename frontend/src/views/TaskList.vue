<template>
  <div>
    <div style="display: flex; justify-content: space-between; margin-bottom: 16px;">
      <h2>Download Tasks ({{ taskList.length }})</h2>
      <div>
        <el-button type="primary" @click="addDialog.open()">+ Add Torrent</el-button>
        <el-button @click="pauseAll">Pause All</el-button>
      </div>
    </div>

    <el-table :data="taskList" stripe style="width: 100%" @row-click="goDetail">
      <el-table-column prop="name" label="Name" min-width="300" show-overflow-tooltip />
      <el-table-column label="Progress" width="200">
        <template #default="{ row }">
          <el-progress :percentage="Math.round(row.progress * 100)" :status="row.state === 'seeding' ? 'success' : ''" />
        </template>
      </el-table-column>
      <el-table-column label="↓ Speed" width="120">
        <template #default="{ row }">{{ formatSpeed(row.download_rate) }}</template>
      </el-table-column>
      <el-table-column label="↑ Speed" width="120">
        <template #default="{ row }">{{ formatSpeed(row.upload_rate) }}</template>
      </el-table-column>
      <el-table-column label="Seeds/Peers" width="120">
        <template #default="{ row }">{{ row.seeds }}/{{ row.peers }}</template>
      </el-table-column>
      <el-table-column label="State" width="150">
        <template #default="{ row }">
          <el-tag :type="stateTag(row.state)" size="small">{{ row.state }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="Actions" width="200" fixed="right">
        <template #default="{ row }">
          <el-button v-if="row.state !== 'paused'" size="small" @click.stop="tasks.pause(row.id)">Pause</el-button>
          <el-button v-else size="small" type="primary" @click.stop="tasks.resume(row.id)">Resume</el-button>
          <el-button size="small" type="danger" @click.stop="removeTask(row.id)">Delete</el-button>
        </template>
      </el-table-column>
    </el-table>

    <AddTaskDialog ref="addDialog" />
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { tasks, createTaskWebSocket } from '../api'
import { ElMessage, ElMessageBox } from 'element-plus'
import AddTaskDialog from '../components/AddTaskDialog.vue'

const router = useRouter()
const addDialog = ref()
const taskList = ref([])
let ws = null

function formatSpeed(bps) {
  if (!bps) return '0 B/s'
  if (bps < 1024) return bps + ' B/s'
  if (bps < 1048576) return (bps / 1024).toFixed(1) + ' KB/s'
  return (bps / 1048576).toFixed(2) + ' MB/s'
}

function stateTag(state) {
  const map = { downloading: '', finished: 'success', seeding: 'success', paused: 'warning', downloading_metadata: 'info' }
  return map[state] || 'info'
}

function goDetail(row) {
  router.push(`/tasks/${row.id}`)
}

async function removeTask(id) {
  try {
    await ElMessageBox.confirm('Delete this torrent? Files will be kept.', 'Confirm', { type: 'warning' })
    await tasks.remove(id, false)
    ElMessage.success('Removed')
  } catch {}
}

async function pauseAll() {
  for (const t of taskList.value) {
    if (t.state !== 'paused') {
      try { await tasks.pause(t.id) } catch {}
    }
  }
}

onMounted(async () => {
  const resp = await tasks.list()
  taskList.value = resp.data

  ws = createTaskWebSocket((data) => {
    if (data.type === 'task_update') {
      taskList.value = data.tasks
    }
  })
})

onUnmounted(() => { if (ws) ws.close() })
</script>
