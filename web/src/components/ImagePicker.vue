<script setup lang="ts">
import { ImagePlus, LoaderCircle } from 'lucide-vue-next'
import { ref } from 'vue'
import { ApiError } from '../api'

// Envia assim que a imagem é escolhida e mostra a que ficou salva no servidor.
const props = defineProps<{
  url: string | null
  label: string
  upload: (file: File) => Promise<unknown>
  remove: () => Promise<unknown>
}>()

const busy = ref(false)
const error = ref('')

async function run(action: () => Promise<unknown>) {
  busy.value = true
  error.value = ''
  try {
    await action()
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'Não foi possível salvar a imagem'
  } finally {
    busy.value = false
  }
}

function choose(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (file) void run(() => props.upload(file))
}
</script>

<template>
  <div class="flex flex-wrap items-center gap-3">
    <img
      v-if="url"
      :src="url"
      :alt="label"
      class="size-16 rounded-2xl bg-canvas object-cover ring-1 ring-ink/10"
    />
    <span v-else class="grid size-16 place-items-center rounded-2xl bg-canvas text-ink/30">
      <ImagePlus class="size-6" />
    </span>
    <div>
      <span class="block text-sm font-semibold">{{ label }}</span>
      <span class="mt-1 flex items-center gap-3 text-sm font-bold text-brand-700">
        <label class="cursor-pointer">
          {{ url ? 'Trocar' : 'Enviar imagem' }}
          <input
            type="file"
            accept="image/png,image/jpeg,image/webp"
            class="sr-only"
            :disabled="busy"
            @change="choose"
          />
        </label>
        <button v-if="url" type="button" class="text-rose-600" :disabled="busy" @click="run(remove)">
          Remover
        </button>
        <LoaderCircle v-if="busy" class="size-4 animate-spin" />
      </span>
      <span class="block text-xs text-ink/50">PNG, JPEG ou WebP, até 1 MB.</span>
      <span v-if="error" class="block text-xs font-medium text-rose-700">{{ error }}</span>
    </div>
  </div>
</template>
