<script setup lang="ts">
import { Users } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { agendaApi, type Customer } from '../api'
import { initials, maskPhone } from '../format'

const props = defineProps<{ businessId: string; timezone: string }>()

const customers = ref<Customer[]>()

const date = (iso: string) =>
  new Date(iso).toLocaleDateString('pt-BR', { timeZone: props.timezone, dateStyle: 'short' })

onMounted(async () => {
  customers.value = await agendaApi.customers(props.businessId)
})
</script>

<template>
  <section class="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-ink/5">
    <h2 class="flex items-center gap-2 text-lg font-bold"><Users class="size-5" /> Clientes</h2>
    <p class="text-sm text-ink/50">Quem já agendou, do atendimento mais recente para o mais antigo.</p>

    <div v-if="!customers" class="mt-5 h-32 animate-pulse rounded-2xl bg-canvas" />
    <p v-else-if="!customers.length" class="mt-5 rounded-2xl bg-canvas p-4 text-center text-sm text-ink/50">
      Nenhum cliente ainda.
    </p>
    <ul v-else class="mt-5 max-h-96 space-y-2 overflow-y-auto">
      <li
        v-for="customer in customers"
        :key="customer.email ?? customer.phone!"
        class="flex items-center gap-4 rounded-2xl bg-canvas p-3"
      >
        <span
          class="grid size-10 shrink-0 place-items-center rounded-full bg-linear-to-br from-brand-400 to-brand-700 text-sm font-bold text-white"
        >
          {{ initials(customer.name) }}
        </span>
        <div class="min-w-0 flex-1">
          <p class="truncate font-semibold">{{ customer.name }}</p>
          <p class="truncate text-xs text-ink/50">
            {{ [customer.phone && maskPhone(customer.phone), customer.email].filter(Boolean).join(' · ') }}
          </p>
        </div>
        <div class="shrink-0 text-right text-xs text-ink/50">
          <p>
            <span class="font-bold text-ink">{{ customer.bookings }}</span>
            {{ customer.bookings === 1 ? 'agendamento' : 'agendamentos' }}
            <span v-if="customer.no_shows" class="font-bold text-rose-600">
              · {{ customer.no_shows }} {{ customer.no_shows === 1 ? 'falta' : 'faltas' }}
            </span>
          </p>
          <p>Último: {{ date(customer.last_booking_at) }}</p>
        </div>
      </li>
    </ul>
  </section>
</template>
