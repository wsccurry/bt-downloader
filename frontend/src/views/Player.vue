<template>
  <div>
    <el-page-header @back="$router.back()" :title="'Back'" :content="'Streaming Player'" />
    <div style="margin-top: 20px; background: #000; border-radius: 8px; overflow: hidden;">
      <video
        ref="videoRef"
        controls
        autoplay
        style="width: 100%; max-height: 80vh;"
        :src="streamUrl"
      >
        Your browser does not support video playback.
      </video>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({ id: String, fileIndex: [String, Number] })
const streamUrl = computed(() => `/api/tasks/${props.id}/stream/${props.fileIndex}`)
</script>
