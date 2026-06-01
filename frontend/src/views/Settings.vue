<template>
  <div style="max-width: 600px;">
    <h2>Settings</h2>
    <el-form :model="form" label-position="top" v-loading="loading">
      <el-divider content-position="left">Connection</el-divider>
      <el-form-item label="Listening Port">
        <el-input-number v-model="form.listen_port" :min="1024" :max="65535" />
      </el-form-item>
      <el-form-item label="Encryption Mode">
        <el-select v-model="form.encryption_mode">
          <el-option value="prefer" label="Prefer (Recommended)" />
          <el-option value="force" label="Force (Max obfuscation)" />
          <el-option value="disabled" label="Disabled" />
        </el-select>
      </el-form-item>
      <el-form-item label="Enable uTP (UDP transport)">
        <el-switch v-model="form.enable_utp" />
      </el-form-item>
      <el-form-item label="Enable DHT">
        <el-switch v-model="form.enable_dht" />
      </el-form-item>

      <el-divider content-position="left">Speed Limits</el-divider>
      <el-form-item label="Download Limit (0 = unlimited, bytes/sec)">
        <el-input-number v-model="form.download_rate_limit" :min="0" :step="1048576" />
      </el-form-item>
      <el-form-item label="Upload Limit (0 = unlimited, bytes/sec)">
        <el-input-number v-model="form.upload_rate_limit" :min="0" :step="1048576" />
      </el-form-item>

      <el-divider content-position="left">Advanced</el-divider>
      <el-form-item label="Disk Cache (MB)">
        <el-input-number v-model="form.disk_cache_mb" :min="16" :max="4096" :step="64" />
      </el-form-item>
      <el-form-item label="Max Connections (global)">
        <el-input-number v-model="form.max_connections_global" :min="50" :max="5000" :step="100" />
      </el-form-item>
      <el-form-item label="Active Downloads">
        <el-input-number v-model="form.active_downloads" :min="1" :max="50" />
      </el-form-item>
      <el-form-item label="Download Directory">
        <el-input v-model="form.download_dir" />
      </el-form-item>

      <el-form-item>
        <el-button type="primary" @click="save" :loading="saving">Save Settings</el-button>
      </el-form-item>
    </el-form>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { settings } from '../api'
import { ElMessage } from 'element-plus'

const loading = ref(true)
const saving = ref(false)
const form = ref({})

onMounted(async () => {
  const resp = await settings.get()
  form.value = resp.data
  loading.value = false
})

async function save() {
  saving.value = true
  try {
    await settings.update(form.value)
    ElMessage.success('Settings saved (some changes require restart)')
  } catch (e) {
    ElMessage.error('Failed to save settings')
  } finally {
    saving.value = false
  }
}
</script>
