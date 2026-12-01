<script setup lang="ts">
import { CreditCard, ExternalLink, LoaderCircle, TriangleAlert } from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import { ApiError, billingApi, type BillingType, type Plan, type Subscription } from '../api'
import { currency } from '../format'

const props = defineProps<{ businessId: string }>()

const STATUS = {
  trialing: ['Teste grátis', 'bg-brand-100 text-brand-800'],
  active: ['Ativa', 'bg-brand-100 text-brand-800'],
  past_due: ['Pagamento atrasado', 'bg-rose-100 text-rose-700'],
  canceled: ['Cancelada', 'bg-canvas text-ink/60'],
  expired: ['Teste encerrado', 'bg-rose-100 text-rose-700'],
} as const
const BILLING_TYPES: Record<BillingType, string> = {
  PIX: 'Pix',
  BOLETO: 'Boleto',
  CREDIT_CARD: 'Cartão',
  UNDEFINED: 'Escolher ao pagar',
}

const subscription = ref<Subscription>()
const billingType = ref<BillingType>('PIX')
const cpfCnpj = ref('')
const subscribing = ref(false)
const confirmingCancel = ref(false)
const expanded = ref(false)
const busy = ref(false)
const error = ref('')

const daysLeft = computed(() => {
  const left = Date.parse(subscription.value?.trial_ends_at ?? '') - Date.now()
  return Math.max(0, Math.ceil(left / 86_400_000))
})
const warning = computed(() => {
  const status = subscription.value?.status
  if (status === 'trialing' && daysLeft.value <= 3)
    return `Seu teste grátis acaba em ${daysLeft.value} ${daysLeft.value === 1 ? 'dia' : 'dias'}. \
Assine para continuar recebendo agendamentos.`
  if (status === 'past_due')
    return 'Pagamento atrasado. Com mais de 3 dias de atraso, o estabelecimento sai do ar.'
  if (status === 'expired')
    return 'Seu teste grátis acabou e o estabelecimento saiu do ar. Assine para voltar.'
  return ''
})
const canSubscribe = computed(
  () =>
    !subscription.value?.payment_url &&
    ['trialing', 'expired', 'canceled'].includes(subscription.value?.status ?? ''),
)
const canCancel = computed(
  () => subscription.value?.status !== 'canceled' || !!subscription.value.payment_url,
)

function day(date: string) {
  return new Date(`${date}T12:00:00Z`).toLocaleDateString('pt-BR', { timeZone: 'UTC' })
}

async function run(action: () => Promise<Subscription>, failure: string) {
  busy.value = true
  error.value = ''
  try {
    subscription.value = await action()
    return true
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : failure
    return false
  } finally {
    busy.value = false
  }
}

async function subscribe() {
  const plan = subscription.value!.plan
  const digits = cpfCnpj.value.replace(/\D/g, '')
  const checkout = () => billingApi.checkout(props.businessId, plan, billingType.value, digits)
  if (await run(checkout, 'Não foi possível assinar')) subscribing.value = false
}

function changePlan(plan: Plan) {
  void run(() => billingApi.changePlan(props.businessId, plan.id), 'Não foi possível trocar de plano')
}

async function cancel() {
  if (await run(() => billingApi.cancel(props.businessId), 'Não foi possível cancelar'))
    confirmingCancel.value = false
}

onMounted(() =>
  run(() => billingApi.subscription(props.businessId), 'Assinatura indisponível no momento'),
)
</script>

<template>
  <section class="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-ink/5">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h2 class="flex items-center gap-2 text-lg font-bold">
        <CreditCard class="size-5" /> Minha assinatura
      </h2>
      <div v-if="subscription" class="flex items-center gap-3">
        <span :class="STATUS[subscription.status][1]" class="rounded-full px-3 py-1 text-xs font-bold">
          {{ STATUS[subscription.status][0] }}
        </span>
        <button
          v-if="subscription.status === 'active'"
          class="text-sm font-bold text-brand-700 hover:underline"
          :aria-expanded="expanded"
          @click="expanded = !expanded"
        >
          {{ expanded ? 'Fechar' : 'Gerenciar' }}
        </button>
      </div>
    </div>

    <p
      v-if="warning"
      class="mt-4 flex items-start gap-2 rounded-xl bg-amber-50 p-4 text-sm font-medium text-amber-900 ring-1 ring-amber-200"
    >
      <TriangleAlert class="mt-0.5 size-4 shrink-0" /> {{ warning }}
    </p>

    <!-- Com a assinatura em dia, o card fica fechado para não empurrar a agenda. -->
    <template v-if="subscription && (subscription.status !== 'active' || expanded)">
      <p class="mt-4 text-sm text-ink/60">
        <template v-if="subscription.status === 'trialing'">
          Teste grátis: {{ daysLeft }} {{ daysLeft === 1 ? 'dia restante' : 'dias restantes' }}
          (até {{ day(subscription.trial_ends_at.slice(0, 10)) }}).
        </template>
        <template v-if="subscription.next_due_date">
          {{ subscription.status === 'past_due' ? 'Vencida em' : 'Próximo vencimento:' }}
          {{ day(subscription.next_due_date) }}.
        </template>
      </p>

      <div class="mt-4 grid gap-3 sm:grid-cols-2">
        <div
          v-for="plan in subscription.plans"
          :key="plan.id"
          :class="plan.id === subscription.plan ? 'bg-brand-50 ring-brand-300' : 'bg-canvas ring-transparent'"
          class="flex items-center justify-between gap-3 rounded-2xl p-4 ring-1"
        >
          <div>
            <p class="font-bold">{{ plan.name }}</p>
            <p class="text-xs text-ink/50">
              {{ currency(plan.price_cents) }}/mês ·
              {{ plan.max_professionals === 1 ? '1 profissional' : `até ${plan.max_professionals} profissionais` }}
            </p>
          </div>
          <span v-if="plan.id === subscription.plan" class="text-xs font-bold text-brand-800">
            Seu plano
          </span>
          <button
            v-else
            :disabled="busy"
            class="text-sm font-bold text-brand-700 hover:underline disabled:opacity-50"
            @click="changePlan(plan)"
          >
            Trocar
          </button>
        </div>
      </div>

      <div class="mt-5 flex flex-wrap items-center gap-3">
        <a
          v-if="subscription.payment_url"
          :href="subscription.payment_url"
          target="_blank"
          rel="noopener"
          class="inline-flex items-center gap-2 rounded-full bg-brand-700 px-5 py-2.5 text-sm font-bold text-white transition hover:bg-brand-800"
        >
          Pagar <ExternalLink class="size-4" />
        </a>
        <button
          v-if="canSubscribe && !subscribing"
          class="inline-flex items-center gap-2 rounded-full bg-brand-700 px-5 py-2.5 text-sm font-bold text-white transition hover:bg-brand-800"
          @click="(subscribing = true), (confirmingCancel = false)"
        >
          Assinar
        </button>
        <button
          v-if="canCancel && !confirmingCancel"
          class="text-sm font-semibold text-ink/50 hover:text-rose-600"
          @click="(confirmingCancel = true), (subscribing = false)"
        >
          Cancelar assinatura
        </button>
      </div>

      <form v-if="subscribing" class="mt-5 space-y-3" @submit.prevent="subscribe">
        <div class="flex flex-wrap gap-2">
          <label
            v-for="(label, type) in BILLING_TYPES"
            :key="type"
            class="flex cursor-pointer items-center gap-1.5 rounded-full bg-canvas px-3 py-1.5 text-sm ring-1 ring-ink/10 has-checked:bg-brand-50 has-checked:text-brand-800 has-checked:ring-brand-300"
          >
            <input v-model="billingType" type="radio" :value="type" class="sr-only" />
            {{ label }}
          </label>
        </div>
        <label class="block">
          <span class="text-sm text-ink/60">CPF ou CNPJ de quem paga</span>
          <input
            v-model="cpfCnpj"
            required
            inputmode="numeric"
            pattern="\D*(\d\D*){11}|\D*(\d\D*){14}"
            placeholder="000.000.000-00"
            class="mt-1 w-full rounded-xl bg-canvas px-4 py-2.5 ring-1 ring-ink/10 outline-none focus:ring-2 focus:ring-brand-500"
          />
        </label>
        <div class="flex items-center gap-3">
          <button
            type="submit"
            :disabled="busy"
            class="inline-flex items-center gap-2 rounded-full bg-brand-700 px-5 py-2.5 text-sm font-bold text-white transition hover:bg-brand-800 disabled:opacity-50"
          >
            <LoaderCircle v-if="busy" class="size-4 animate-spin" /> Gerar link de pagamento
          </button>
          <button type="button" class="text-sm font-semibold text-ink/50" @click="subscribing = false">
            Voltar
          </button>
        </div>
      </form>

      <div v-if="confirmingCancel" class="mt-5 rounded-2xl bg-rose-50 p-4 text-sm ring-1 ring-rose-200">
        <p class="font-semibold text-rose-800">Cancelar a assinatura?</p>
        <p class="mt-1 text-rose-700">
          As próximas cobranças param. O estabelecimento fica no ar até o fim do teste ou do mês já
          pago.
        </p>
        <div class="mt-3 flex items-center gap-3">
          <button
            :disabled="busy"
            class="inline-flex items-center gap-2 rounded-full bg-rose-600 px-4 py-2 font-bold text-white hover:bg-rose-700 disabled:opacity-50"
            @click="cancel"
          >
            <LoaderCircle v-if="busy" class="size-4 animate-spin" /> Sim, cancelar
          </button>
          <button class="font-semibold text-ink/50" @click="confirmingCancel = false">Voltar</button>
        </div>
      </div>
    </template>

    <p v-if="error" class="mt-4 rounded-xl bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700">
      {{ error }}
    </p>
  </section>
</template>
