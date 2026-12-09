<script setup lang="ts">
import { LoaderCircle, Trash2, Users } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { agendaApi, ApiError, type Customer } from '../api'
import { initials, maskPhone } from '../format'

const props = defineProps<{ businessId: string; timezone: string }>()

const customers = ref<Customer[]>()
const erasing = ref('')
const error = ref('')

const contact = (customer: Customer) => customer.email ?? customer.phone!

// LGPD: o cliente pede e o dono apaga na hora; os atendimentos ficam na agenda, sem nome nem contato.
async function erase(customer: Customer) {
  const question =
    `Apagar o nome, o e-mail e o telefone de ${customer.name}? Os atendimentos continuam nos ` +
    'números do painel, sem identificar a pessoa. Não dá para desfazer.'
  if (!confirm(question)) return
  erasing.value = contact(customer)
  error.value = ''
  try {
    await agendaApi.eraseCustomer(props.businessId, contact(customer))
    customers.value = customers.value?.filter((c) => c !== customer)
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'Não foi possível apagar os dados'
  } finally {
    erasing.value = ''
  }
}

const date = (iso: string) =>
  new Date(iso).toLocaleDateString('pt-BR', { timeZone: props.timezone, dateStyle: 'short' })

onMounted(async () => {
  customers.value = await agendaApi.customers(props.businessId)
})
</script>

<template>
  <section class="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-ink/5">
    <h2 class="flex items-center gap-2 text-lg font-bold"><Users class="size-5" /> Clientes</h2>
    <p class="text-sm text-ink/50">
      Quem já agendou, do atendimento mais recente para o mais antigo. Se um cliente pedir, apague os
      dados dele pela lixeira.
    </p>
    <p v-if="error" class="mt-4 rounded-2xl bg-rose-50 p-3 text-sm font-medium text-rose-700">
      {{ error }}
    </p>

    <div v-if="!customers" class="mt-5 h-32 animate-pulse rounded-2xl bg-canvas" />
    <p v-else-if="!customers.length" class="mt-5 rounded-2xl bg-canvas p-4 text-center text-sm text-ink/50">
      Nenhum cliente ainda.
    </p>
    <ul v-else class="mt-5 max-h-96 space-y-2 overflow-y-auto">
      <li
        v-for="customer in customers"
        :key="contact(customer)"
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
        <button
          :disabled="erasing === contact(customer)"
          class="grid size-9 shrink-0 place-items-center rounded-xl text-ink/40 transition hover:bg-rose-50 hover:text-rose-600 disabled:opacity-50"
          :aria-label="`Apagar os dados de ${customer.name}`"
          title="Apagar os dados (LGPD)"
          @click="erase(customer)"
        >
          <LoaderCircle v-if="erasing === contact(customer)" class="size-4 animate-spin" />
          <Trash2 v-else class="size-4" />
        </button>
      </li>
    </ul>
  </section>
</template>
