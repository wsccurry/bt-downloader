<template>
  <el-dialog v-model="visible" title="Add Torrent" width="500px">
    <el-form label-position="top">
      <el-form-item label="Magnet URI or Torrent File Path">
        <el-input v-model="source" placeholder="magnet:?xt=urn:btih:..." clearable />
      </el-form-item>
      <el-form-item label="Or Upload .torrent File">
        <el-upload
          ref="uploadRef"
          :auto-upload="false"
          :limit="1"
          accept=".torrent"
          :on-change="onFileChange"
        >
          <el-button type="primary" plain>Select File</el-button>
        </el-upload>
      </el-form-item>
      <el-form-item label="Save Path (optional)">
        <el-input v-model="savePath" placeholder="Leave empty for default" clearable />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="visible = false">Cancel</el-button>
      <el-button type="primary" @click="submit" :loading="loading">Add</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref } from 'vue'
import { tasks } from '../api'
import { ElMessage } from 'element-plus'

const visible = ref(false)
const source = ref('')
const savePath = ref('')
const loading = ref(false)
const uploadRef = ref()
const selectedFile = ref(null)

function onFileChange(file) {
  selectedFile.value = file.raw
}

async function submit() {
  loading.value = true
  try {
    await tasks.add(source.value || null, savePath.value || null, selectedFile.value)
    ElMessage.success('Torrent added')
    visible.value = false
    source.value = ''
    savePath.value = ''
    selectedFile.value = null
    if (uploadRef.value) uploadRef.value.clearFiles()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || 'Failed to add torrent')
  } finally {
    loading.value = false
  }
}

function open() { visible.value = true }

defineExpose({ open })
</script>
