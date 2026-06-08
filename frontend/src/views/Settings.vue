<template>
  <div style="max-width: 600px;">
    <h2>Settings</h2>

    <el-alert
      v-if="sysInfo"
      :title="runtimeAlert.title"
      :type="runtimeAlert.type"
      :description="runtimeAlert.desc"
      show-icon
      :closable="false"
      style="margin-bottom: 20px;"
    />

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
        <div style="display: flex; align-items: center; gap: 12px;">
          <el-switch v-model="form.enable_utp" />
          <el-tag v-if="sysInfo" :type="featureTag(sysInfo.utp_enabled, form.enable_utp)" size="small">
            {{ featureLabel(sysInfo.utp_enabled, form.enable_utp, sysInfo.utp_disabled_reason) }}
          </el-tag>
        </div>
      </el-form-item>

      <el-form-item label="Enable DHT (Distributed Hash Table)">
        <div style="display: flex; align-items: center; gap: 12px;">
          <el-switch v-model="form.enable_dht" />
          <el-tag v-if="sysInfo" :type="featureTag(sysInfo.dht_enabled, form.enable_dht)" size="small">
            {{ featureLabel(sysInfo.dht_enabled, form.enable_dht, sysInfo.dht_disabled_reason) }}
          </el-tag>
        </div>
      </el-form-item>

      <el-form-item label="Enable LSD (Local Service Discovery)">
        <div style="display: flex; align-items: center; gap: 12px;">
          <el-switch v-model="form.enable_lsd" />
          <el-tag v-if="sysInfo" :type="featureTag(sysInfo.lsd_enabled, form.enable_lsd)" size="small">
            {{ featureLabel(sysInfo.lsd_enabled, form.enable_lsd, sysInfo.lsd_disabled_reason) }}
          </el-tag>
        </div>
      </el-form-item>

      <el-divider content-position="left">Speed Limits</el-divider>
      <el-form-item label="Download Limit (0 = unlimited, bytes/sec)">
        <el-input-number v-model="form.download_rate_limit" :min="0" :step="1048576" />
      </el-form-item>
      <el-form-item label="Upload Limit (0 = unlimited, bytes/sec)">
        <el-input-number v-model="form.upload_rate_limit" :min="0" :step="1048576" />
      </el-form-item>

      <el-divider content-position="left">Advanced</el-divider>
      <el-form-item label="SSRF Mitigation">
        <div style="display: flex; align-items: center; gap: 12px;">
          <el-switch
            v-model="form.ssrf_mitigation"
            :disabled="isDocker"
          />
          <el-tag v-if="sysInfo && !isDocker" :type="sysInfo.ssrf_mitigation ? 'success' : 'warning'" size="small">
            {{ sysInfo.ssrf_mitigation ? 'Active' : 'Disabled' }}
          </el-tag>
          <span v-if="isDocker" style="color: var(--el-text-color-secondary); font-size: 12px;">
            Docker mode: forced off
          </span>
        </div>
        <div style="color: var(--el-text-color-secondary); font-size: 12px; margin-top: 4px;">
          Disabling may fix tracker connection issues in some network environments. Takes effect immediately.
        </div>
      </el-form-item>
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
import { ref, computed, onMounted } from 'vue'
import { settings, system } from '../api'
import { ElMessage } from 'element-plus'

const loading = ref(true)
const saving = ref(false)
const form = ref({})
const sysInfo = ref(null)

const isDocker = computed(() => sysInfo.value?.runtime === 'docker')

const runtimeAlert = computed(() => {
  if (!sysInfo.value) return {}
  if (isDocker.value) {
    return {
      title: 'Running in Docker mode',
      type: 'warning',
      desc: 'DHT, uTP, and LSD are disabled due to Docker networking limitations. UDP traffic does not pass through Docker Desktop for Windows. Only HTTPS trackers are used.',
    }
  }
  return {
    title: 'Running in native mode',
    type: 'success',
    desc: 'All BitTorrent features are available (DHT, uTP, LSD, all tracker types).',
  }
})

function featureTag(enabled, userEnabled) {
  if (enabled) return 'success'
  if (userEnabled) return 'warning'
  return 'info'
}

function featureLabel(enabled, userEnabled, reason) {
  if (enabled) return 'Active'
  if (userEnabled && reason) return reason
  return 'Off'
}

onMounted(async () => {
  const [settingsResp, sysResp] = await Promise.all([
    settings.get(),
    system.getInfo(),
  ])
  form.value = settingsResp.data
  sysInfo.value = sysResp.data
  loading.value = false
})

async function save() {
  saving.value = true
  try {
    await settings.update(form.value)
    const [settingsResp, sysResp] = await Promise.all([
      settings.get(),
      system.getInfo(),
    ])
    form.value = settingsResp.data
    sysInfo.value = sysResp.data
    ElMessage.success('Settings saved')
  } catch (e) {
    ElMessage.error('Failed to save settings')
  } finally {
    saving.value = false
  }
}
</script>
