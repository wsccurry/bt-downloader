<template>
  <div v-if="task">
    <el-page-header @back="$router.push('/')" :title="'Back'" :content="task.name" />

    <el-descriptions :column="3" border style="margin-top: 16px;">
      <el-descriptions-item label="State">
        <el-tag :type="task.state === 'seeding' ? 'success' : task.state === 'paused' ? 'warning' : ''">
          {{ task.state }}
        </el-tag>
      </el-descriptions-item>
      <el-descriptions-item label="Progress">
        <el-progress :percentage="Math.round(task.progress * 100)" />
      </el-descriptions-item>
      <el-descriptions-item label="Size">{{ formatSize(task.total_size) }}</el-descriptions-item>
      <el-descriptions-item label="↓ Speed">{{ formatSpeed(task.download_rate) }}</el-descriptions-item>
      <el-descriptions-item label="↑ Speed">{{ formatSpeed(task.upload_rate) }}</el-descriptions-item>
      <el-descriptions-item label="Seeds / Peers">{{ task.seeds }} / {{ task.peers }}</el-descriptions-item>
    </el-descriptions>

    <div style="margin-top: 16px; display: flex; gap: 8px;">
      <el-button v-if="task.state !== 'paused'" @click="pauseTask">Pause</el-button>
      <el-button v-else type="primary" @click="resumeTask">Resume</el-button>
      <el-button type="danger" @click="removeTask">Delete</el-button>
    </div>

    <h3 style="margin-top: 24px;">Files</h3>
    <el-table :data="files" stripe style="width: 100%">
      <el-table-column prop="name" label="Name" min-width="300" show-overflow-tooltip />
      <el-table-column label="Size" width="120">
        <template #default="{ row }">{{ formatSize(row.size) }}</template>
      </el-table-column>
      <el-table-column label="Progress" width="150">
        <template #default="{ row }">
          <el-progress :percentage="Math.round(row.progress * 100)" />
        </template>
      </el-table-column>
      <el-table-column label="Priority" width="140">
        <template #default="{ row }">
          <el-select size="small" :model-value="row.priority" @change="(v) => setPriority(row.index, v)">
            <el-option :value="0" label="Ignore" />
            <el-option :value="1" label="Low" />
            <el-option :value="4" label="Normal" />
            <el-option :value="7" label="High" />
          </el-select>
        </template>
      </el-table-column>
      <el-table-column label="Play" width="80">
        <template #default="{ row }">
          <el-button
            v-if="isMediaFile(row.name)"
            size="small"
            type="primary"
            circle
            @click="$router.push(`/play/${id}/${row.index}`)"
          >▶</el-button>
        </template>
      </el-table-column>
    </el-table>
  </div>
  <div v-else>
    <el-empty description="Loading..." />
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { tasks, createTaskWebSocket } from '../api'
import { ElMessage, ElMessageBox } from 'element-plus'

const props = defineProps({ id: String })
const route = useRoute()
const router = useRouter()
const task = ref(null)
const files = ref([])
let ws = null

function formatSpeed(bps) {
  if (!bps) return '0 B/s'
  if (bps < 1048576) return (bps / 1024).toFixed(1) + ' KB/s'
  return (bps / 1048576).toFixed(2) + ' MB/s'
}

function formatSize(bytes) {
  if (!bytes) return '0 B'
  if (bytes < 1048576) return (bytes / 1024).toFixed(1) + ' KB'
  if (bytes < 1073741824) return (bytes / 1048576).toFixed(1) + ' MB'
  return (bytes / 1073741824).toFixed(2) + ' GB'
}

function isMediaFile(name) {
  const exts = ['.mp4', '.mkv', '.avi', '.mp3', '.flac', '.wav', '.webm']
  return exts.some(e => name.toLowerCase().endsWith(e))
}

async function loadFiles() {
  try {
    const resp = await tasks.getFiles(props.id)
    files.value = resp.data
  } catch {}
}

function setPriority(fileIndex, priority) {
  tasks.setFilePriority(props.id, fileIndex, priority)
}

async function pauseTask() { await tasks.pause(props.id) }
async function resumeTask() { await tasks.resume(props.id) }
async function removeTask() {
  try {
    await ElMessageBox.confirm('Delete this torrent?', 'Confirm', { type: 'warning' })
    await tasks.remove(props.id)
    router.push('/')
  } catch {}
}

onMounted(async () => {
  loadFiles()
  ws = createTaskWebSocket((data) => {
    if (data.type === 'task_update') {
      const found = data.tasks.find(t => t.id === props.id)
      if (found) task.value = found
    }
  })
})

onUnmounted(() => { if (ws) ws.close() })
</script>
