<script setup lang="ts">
import { CalendarOff, LoaderCircle, X } from 'lucide-vue-next'
import { ref } from 'vue'
import { agendaApi, ApiError, type BusinessDetail } from '../api'
import { zonedIso } from '../format'

const props = defineProps<{ business: BusinessDetail; day: string }>()
const emit = defineEmits<{ close: []; saved: [] }>()

const professionalId = ref('')
const startDate = ref(props.day)
const startClock = ref('12:00')
const endDate = ref(props.day)
const endClock = ref('13:00')
const reason = ref('')
const saving = ref(false)
const error = ref('')

const field =
  'mt-1.5 w-full rounded-xl bg-canvas px-4 py-2.5 font-normal ring-1 ring-ink/10 outline-none focus:ring-2 focus:ring-brand-500'

async function save() {
  saving.value = true
  error.value = ''
  const tz = props.business.timezone
  try {
    await agendaApi.createBlock(props.business.id, {
      professional_id: professionalId.value || null,
      starts_at: zonedIso(startDate.value, startClock.value, tz),
      ends_at: zonedIso(endDate.value, endClock.value, tz),
      reason: reason.value,
    })
    emit('saved')
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'Não foi possível bloquear'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="fixed inset-0 z-40 grid place-items-center bg-ink/40 p-4" @click.self="emit('close')">
    <form
      class="w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl"
      role="dialog"
      aria-label="Bloquear horário"
      @submit.prevent="save"
    >
      <header class="flex items-start justify-between gap-4">
        <div>
          <p class="flex items-center gap-2 text-sm font-semibold text-brand-700">
            <CalendarOff class="size-4" /> Bloquear horário
          </p>
          <h2 class="mt-1 text-lg font-bold">Almoço, folga, feriado ou férias</h2>
          <p class="text-sm text-ink/50">Agendamentos já marcados no período continuam valendo.</p>
        </div>
        <button
          type="button"
          class="grid size-9 place-items-center rounded-xl text-ink/40 hover:bg-canvas"
          aria-label="Fechar"
          @click="emit('close')"
        >
          <X class="size-5" />
        </button>
      </header>

      <div class="mt-5 grid gap-3 text-sm font-semibold sm:grid-cols-2">
        <label class="sm:col-span-2">
          Quem
          <select v-model="professionalId" :class="field">
            <option value="">Todo o estabelecimento</option>
            <option v-for="p in business.professionals" :key="p.id" :value="p.id">
              {{ p.name }}
            </option>
          </select>
        </label>
        <label>
          De
          <input v-model="startDate" type="date" required :class="field" />
        </label>
        <label>
          Hora
          <input v-model="startClock" type="time" required :class="field" />
        </label>
        <label>
          Até
          <input v-model="endDate" type="date" required :class="field" />
        </label>
        <label>
          Hora
          <input v-model="endClock" type="time" required :class="field" />
        </label>
        <label class="sm:col-span-2">
          Motivo (opcional)
          <input v-model="reason" maxlength="120" placeholder="Almoço" :class="field" />
        </label>
      </div>

      <p v-if="error" class="mt-4 rounded-xl bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700">
        {{ error }}
      </p>
      <button
        type="submit"
        :disabled="saving"
        class="mt-5 flex w-full items-center justify-center gap-2 rounded-full bg-brand-700 py-3 font-bold text-white transition hover:bg-brand-800 disabled:opacity-50"
      >
        <LoaderCircle v-if="saving" class="size-5 animate-spin" /> Bloquear
      </button>
    </form>
  </div>
</template>
