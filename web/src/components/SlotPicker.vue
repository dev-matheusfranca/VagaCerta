<script setup lang="ts">
import { CalendarX2 } from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import { api, type BusinessDetail } from '../api'
import { time } from '../format'

const props = defineProps<{ business: BusinessDetail; professionalId: string; serviceId: string }>()
const slot = defineModel<string>({ required: true })

const day = ref('')
const slots = ref<string[]>()

const days = computed(() => {
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: props.business.timezone }).format(
    new Date(),
  )
  const workdays = new Set(
    props.business.professionals
      .find((p) => p.id === props.professionalId)
      ?.working_hours.map((h) => h.weekday),
  )
  return Array.from({ length: 14 }, (_, i) => {
    const date = new Date(`${today}T12:00:00Z`)
    date.setUTCDate(date.getUTCDate() + i)
    const label = (options: Intl.DateTimeFormatOptions) =>
      date.toLocaleDateString('pt-BR', { timeZone: 'UTC', ...options }).replace('.', '')
    return {
      iso: date.toISOString().slice(0, 10),
      weekday: label({ weekday: 'short' }),
      day: date.getUTCDate(),
      month: label({ month: 'short' }),
      name: label({ weekday: 'long', day: 'numeric', month: 'long' }),
      open: workdays.has((date.getUTCDay() + 6) % 7),
    }
  })
})

const selection = computed(() => ({
  business_id: props.business.id,
  professional_id: props.professionalId,
  service_id: props.serviceId,
  date: day.value,
}))

async function loadSlots() {
  const params = selection.value
  slot.value = ''
  slots.value = undefined
  const { slots: free } = await api.availability(params)
  // Descarta respostas atrasadas quando a pessoa troca de dia/serviço antes da anterior chegar.
  if (params === selection.value) slots.value = free
}

watch(
  () => props.professionalId,
  () => {
    day.value = days.value.find((d) => d.open)?.iso ?? ''
  },
  { flush: 'sync', immediate: true },
)
watch(selection, loadSlots, { immediate: true })

defineExpose({ reload: loadSlots })
</script>

<template>
  <div class="-mx-6 mt-4 flex gap-2 overflow-x-auto px-6 pb-2 [scrollbar-width:thin]">
    <button
      v-for="d in days"
      :key="d.iso"
      type="button"
      :disabled="!d.open"
      :aria-label="d.name"
      :aria-pressed="d.iso === day"
      :class="
        d.iso === day
          ? 'bg-brand-700 text-white shadow-lg shadow-brand-700/30'
          : 'bg-canvas hover:bg-brand-50'
      "
      class="flex w-16 shrink-0 flex-col items-center rounded-2xl py-3 transition disabled:cursor-not-allowed disabled:opacity-35"
      @click="day = d.iso"
    >
      <span class="text-xs font-semibold uppercase opacity-70">{{ d.weekday }}</span>
      <span class="text-xl font-extrabold">{{ d.day }}</span>
      <span class="text-xs opacity-70">{{ d.month }}</span>
    </button>
  </div>

  <div class="mt-5">
    <div v-if="!slots" class="grid grid-cols-3 gap-2 sm:grid-cols-5">
      <span v-for="i in 10" :key="i" class="h-11 animate-pulse rounded-xl bg-canvas" />
    </div>
    <div v-else-if="!slots.length" class="space-y-3">
      <p class="flex items-center gap-3 rounded-2xl bg-canvas p-4 text-sm text-ink/60">
        <CalendarX2 class="size-5 shrink-0" /> Nenhum horário livre neste dia.
      </p>
      <slot name="empty" :day="day" />
    </div>
    <div v-else class="grid grid-cols-3 gap-2 sm:grid-cols-5">
      <button
        v-for="s in slots"
        :key="s"
        type="button"
        :aria-pressed="s === slot"
        :class="
          s === slot
            ? 'bg-amber-400 text-brand-950 shadow-md shadow-amber-500/30'
            : 'bg-brand-50 text-brand-800 hover:bg-brand-100'
        "
        class="h-11 rounded-xl text-sm font-bold transition"
        @click="slot = s"
      >
        {{ time(s, business.timezone) }}
      </button>
    </div>
  </div>
</template>
