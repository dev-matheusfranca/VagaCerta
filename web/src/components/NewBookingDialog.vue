<script setup lang="ts">
import { CalendarClock, CalendarPlus, LoaderCircle, X } from 'lucide-vue-next'
import { ref } from 'vue'
import { agendaApi, ApiError, type Booking, type BusinessDetail } from '../api'
import { maskPhone, time, zonedIso } from '../format'

// Com `booking`, remarca esse agendamento; sem ele, encaixa um cliente novo.
const props = defineProps<{ business: BusinessDetail; day: string; booking?: Booking }>()
const emit = defineEmits<{ close: []; saved: [] }>()

const serviceId = ref(props.business.services[0]?.id ?? '')
const professionalId = ref(props.booking?.professional_id ?? props.business.professionals[0]?.id)
const date = ref(props.day)
const clock = ref(props.booking ? time(props.booking.starts_at, props.business.timezone) : '09:00')
const name = ref('')
const phone = ref('')
const email = ref('')
const saving = ref(false)
const error = ref('')

const field =
  'mt-1.5 w-full rounded-xl bg-canvas px-4 py-2.5 font-normal ring-1 ring-ink/10 outline-none focus:ring-2 focus:ring-brand-500'

async function save() {
  saving.value = true
  error.value = ''
  const startsAt = zonedIso(date.value, clock.value, props.business.timezone)
  try {
    if (props.booking) {
      await agendaApi.reschedule(props.booking.id, startsAt, professionalId.value!)
    } else {
      await agendaApi.createBooking(props.business.id, {
        professional_id: professionalId.value!,
        service_id: serviceId.value,
        starts_at: startsAt,
        customer_name: name.value,
        customer_phone: phone.value || null,
        customer_email: email.value || null,
      })
    }
    emit('saved')
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'Não foi possível salvar'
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
      :aria-label="booking ? 'Remarcar agendamento' : 'Novo agendamento'"
      @submit.prevent="save"
    >
      <header class="flex items-start justify-between gap-4">
        <div>
          <p class="flex items-center gap-2 text-sm font-semibold text-brand-700">
            <component :is="booking ? CalendarClock : CalendarPlus" class="size-4" />
            {{ booking ? 'Remarcar' : 'Novo agendamento' }}
          </p>
          <h2 class="mt-1 text-lg font-bold">
            {{ booking ? booking.customer_name : 'Encaixe de balcão ou telefone' }}
          </h2>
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
        <label v-if="!booking" class="sm:col-span-2">
          Serviço
          <select v-model="serviceId" :class="field">
            <option v-for="s in business.services" :key="s.id" :value="s.id">
              {{ s.name }} · {{ s.duration_minutes }} min
            </option>
          </select>
        </label>
        <label class="sm:col-span-2">
          Profissional
          <select v-model="professionalId" :class="field">
            <option v-for="p in business.professionals" :key="p.id" :value="p.id">
              {{ p.name }}
            </option>
          </select>
        </label>
        <label>
          Dia
          <input v-model="date" type="date" required :class="field" />
        </label>
        <label>
          Horário
          <input v-model="clock" type="time" step="1800" required :class="field" />
        </label>
        <template v-if="!booking">
          <label class="sm:col-span-2">
            Nome do cliente
            <input v-model="name" required minlength="2" :class="field" />
          </label>
          <label>
            Celular (opcional)
            <input
              :value="phone"
              type="tel"
              pattern="\(\d{2}\) \d{4,5}-\d{4}"
              title="DDD e número, como (11) 98765-4321"
              placeholder="(11) 98765-4321"
              :class="field"
              @input="phone = maskPhone(($event.target as HTMLInputElement).value)"
            />
          </label>
          <label>
            E-mail (opcional)
            <input v-model="email" type="email" :class="field" />
          </label>
        </template>
      </div>

      <p v-if="error" class="mt-4 rounded-xl bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700">
        {{ error }}
      </p>
      <button
        type="submit"
        :disabled="saving"
        class="mt-5 flex w-full items-center justify-center gap-2 rounded-full bg-brand-700 py-3 font-bold text-white transition hover:bg-brand-800 disabled:opacity-50"
      >
        <LoaderCircle v-if="saving" class="size-5 animate-spin" />
        {{ booking ? 'Remarcar' : 'Agendar' }}
      </button>
    </form>
  </div>
</template>
