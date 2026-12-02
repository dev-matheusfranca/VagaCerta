<script setup lang="ts">
import { LoaderCircle, Plus, Trash2, Users, X } from 'lucide-vue-next'
import { ref } from 'vue'
import { ApiError, mediaApi, settingsApi, type Professional } from '../api'
import ImagePicker from './ImagePicker.vue'

const props = defineProps<{ businessId: string; professionals: Professional[] }>()

// 0 = segunda-feira, como no Catalog.
const WEEKDAYS = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo']

const rows = ref(
  props.professionals.map((p) => ({
    ...p,
    working_hours: p.working_hours.map((h) => ({
      ...h,
      start: h.start.slice(0, 5),
      end: h.end.slice(0, 5),
    })),
  })),
)
const saving = ref('')
const saved = ref('')
const error = ref('')

function add() {
  rows.value.push({
    id: '',
    name: '',
    specialty: '',
    working_hours: [0, 1, 2, 3, 4].map((weekday) => ({ weekday, start: '09:00', end: '18:00' })),
    photo_url: null,
  })
}

async function uploadPhoto(row: Professional, file: File) {
  row.photo_url = (await mediaApi.putPhoto(props.businessId, row.id, file)).photo_url
}

async function removePhoto(row: Professional) {
  await mediaApi.deletePhoto(props.businessId, row.id)
  row.photo_url = null
}

async function save(row: Professional) {
  saving.value = row.id || 'new'
  saved.value = ''
  error.value = ''
  const { id, ...data } = row
  try {
    const result = id
      ? await settingsApi.updateProfessional(props.businessId, id, data)
      : await settingsApi.createProfessional(props.businessId, data)
    row.id = result.id
    saved.value = row.id
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'Não foi possível salvar o profissional'
  } finally {
    saving.value = ''
  }
}

async function remove(row: Professional) {
  if (row.id) {
    if (!confirm(`Remover ${row.name} da agenda?`)) return
    await settingsApi.deleteProfessional(props.businessId, row.id)
  }
  rows.value.splice(rows.value.indexOf(row), 1)
}

const input =
  'rounded-xl bg-canvas px-3 py-2 ring-1 ring-ink/10 outline-none focus:ring-2 focus:ring-brand-500'
</script>

<template>
  <section class="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-ink/5">
    <h2 class="flex items-center gap-2 text-lg font-bold">
      <Users class="size-5" /> Profissionais
    </h2>
    <p class="text-sm text-ink/50">
      Quem atende e em que horários. Um dia pode ter mais de um período, como manhã e tarde.
    </p>

    <ul class="mt-5 space-y-4">
      <li v-for="(row, i) in rows" :key="row.id || i">
        <form class="rounded-2xl bg-canvas/60 p-4" @submit.prevent="save(row)">
          <div class="flex flex-wrap items-end gap-2">
            <label class="min-w-40 flex-1">
              <span class="block text-xs font-semibold text-ink/60">Nome</span>
              <input
                v-model="row.name"
                required
                minlength="2"
                maxlength="120"
                :class="input"
                class="w-full"
              />
            </label>
            <label class="min-w-40 flex-1">
              <span class="block text-xs font-semibold text-ink/60">Especialidade</span>
              <input v-model="row.specialty" maxlength="80" :class="input" class="w-full" />
            </label>
            <button
              type="button"
              class="grid size-9 place-items-center rounded-xl text-ink/40 hover:bg-rose-50 hover:text-rose-600"
              :aria-label="`Remover ${row.name}`"
              @click="remove(row)"
            >
              <Trash2 class="size-4" />
            </button>
          </div>

          <ImagePicker
            v-if="row.id"
            class="mt-4"
            label="Foto"
            :url="row.photo_url"
            :upload="(file: File) => uploadPhoto(row, file)"
            :remove="() => removePhoto(row)"
          />

          <p class="mt-4 text-xs font-semibold text-ink/60">Expediente semanal</p>
          <ul class="mt-2 space-y-2">
            <li
              v-for="(hours, h) in row.working_hours"
              :key="h"
              class="flex flex-wrap items-center gap-2"
            >
              <select v-model.number="hours.weekday" :class="input" aria-label="Dia da semana">
                <option v-for="(label, day) in WEEKDAYS" :key="day" :value="day">
                  {{ label }}
                </option>
              </select>
              <input
                v-model="hours.start"
                type="time"
                required
                :class="input"
                aria-label="Início"
              />
              <span class="text-sm text-ink/50">às</span>
              <input v-model="hours.end" type="time" required :class="input" aria-label="Fim" />
              <button
                type="button"
                class="grid size-9 place-items-center rounded-xl text-ink/40 hover:bg-rose-50 hover:text-rose-600"
                aria-label="Remover período"
                @click="row.working_hours.splice(h, 1)"
              >
                <X class="size-4" />
              </button>
            </li>
          </ul>
          <button
            type="button"
            class="mt-2 inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700"
            @click="row.working_hours.push({ weekday: 0, start: '09:00', end: '18:00' })"
          >
            <Plus class="size-4" /> Período
          </button>

          <div class="mt-4 flex items-center gap-3">
            <button
              type="submit"
              :disabled="saving === (row.id || 'new')"
              class="inline-flex items-center gap-2 rounded-full bg-brand-700 px-4 py-2 text-sm font-bold text-white transition hover:bg-brand-800 disabled:opacity-50"
            >
              <LoaderCircle v-if="saving === (row.id || 'new')" class="size-4 animate-spin" />
              {{ row.id ? 'Salvar' : 'Adicionar' }}
            </button>
            <span v-if="saved && saved === row.id" class="text-sm font-semibold text-brand-700">
              Salvo.
            </span>
          </div>
        </form>
      </li>
    </ul>

    <p v-if="error" class="mt-3 rounded-xl bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700">
      {{ error }}
    </p>
    <button
      class="mt-4 inline-flex items-center gap-2 text-sm font-bold text-brand-700"
      @click="add"
    >
      <Plus class="size-4" /> Novo profissional
    </button>
  </section>
</template>
