<script setup lang="ts">
import { Check, Copy, LoaderCircle, Store } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { ApiError, mediaApi, settingsApi, type Business } from '../api'
import { keycloak } from '../auth'
import { CATEGORIES } from '../format'
import ImagePicker from './ImagePicker.vue'

// Sem estabelecimento, cria o do dono; com ele, edita dados, endereço público e regras da agenda.
const props = defineProps<{ business?: Business }>()
const emit = defineEmits<{ saved: [business: Business] }>()

const form = ref({
  name: props.business?.name ?? '',
  category: props.business?.category ?? 'barbearia',
  address: props.business?.address ?? '',
  phone: props.business?.phone ?? '',
  email: props.business?.email ?? '',
  description: props.business?.description ?? '',
  slug: props.business?.slug ?? '',
  min_advance_minutes: props.business?.min_advance_minutes ?? 60,
  max_advance_days: props.business?.max_advance_days ?? 60,
  cancel_deadline_hours: props.business?.cancel_deadline_hours ?? 2,
  buffer_minutes: props.business?.buffer_minutes ?? 0,
})
const saving = ref(false)
const saved = ref(false)
const copied = ref(false)
const error = ref('')

const host = location.host
const publicUrl = computed(() => `${location.origin}/${props.business?.slug}`)

const RULES = [
  {
    key: 'min_advance_minutes',
    label: 'Antecedência mínima',
    unit: 'minutos',
    min: 0,
    max: undefined,
  },
  { key: 'max_advance_days', label: 'Agenda aberta até', unit: 'dias à frente', min: 1, max: 365 },
  {
    key: 'cancel_deadline_hours',
    label: 'Cliente cancela até',
    unit: 'horas antes',
    min: 0,
    max: undefined,
  },
  {
    key: 'buffer_minutes',
    label: 'Intervalo entre atendimentos',
    unit: 'minutos',
    min: 0,
    max: 120,
  },
] as const

async function submit() {
  saving.value = true
  saved.value = false
  error.value = ''
  try {
    if (props.business) {
      emit('saved', await settingsApi.updateBusiness(props.business.id, form.value))
      saved.value = true
    } else {
      const { name, category, address, phone, description } = form.value
      const business = await settingsApi.createMyBusiness({
        name,
        category,
        address,
        phone,
        description,
      })
      // O token novo traz o grupo do estabelecimento no claim "businesses".
      await keycloak.updateToken(-1)
      emit('saved', business)
    }
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'Não foi possível salvar'
  } finally {
    saving.value = false
  }
}

async function uploadLogo(file: File) {
  emit('saved', await mediaApi.putLogo(props.business!.id, file))
}

async function removeLogo() {
  await mediaApi.deleteLogo(props.business!.id)
  emit('saved', { ...props.business!, logo_url: null })
}

async function copy() {
  await navigator.clipboard.writeText(publicUrl.value)
  copied.value = true
}

const input =
  'w-full rounded-xl bg-canvas px-4 py-2.5 ring-1 ring-ink/10 outline-none focus:ring-2 focus:ring-brand-500'
</script>

<template>
  <form class="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-ink/5" @submit.prevent="submit">
    <h2 class="flex items-center gap-2 text-lg font-bold">
      <Store class="size-5" />
      {{ business ? 'Dados do estabelecimento' : 'Crie seu estabelecimento' }}
    </h2>
    <p v-if="!business" class="text-sm text-ink/50">
      Comece pelo básico. Serviços, profissionais e horários você configura em seguida.
    </p>

    <div class="mt-5 grid gap-4 sm:grid-cols-2">
      <label class="block">
        <span class="text-sm font-semibold">Nome</span>
        <input
          v-model="form.name"
          required
          minlength="2"
          maxlength="120"
          :class="input"
          class="mt-1"
        />
      </label>
      <label class="block">
        <span class="text-sm font-semibold">Categoria</span>
        <select v-model="form.category" :class="input" class="mt-1">
          <option v-for="(item, key) in CATEGORIES" :key="key" :value="key">
            {{ item.label }}
          </option>
        </select>
      </label>
      <label class="block">
        <span class="text-sm font-semibold">Endereço</span>
        <input v-model="form.address" required maxlength="200" :class="input" class="mt-1" />
      </label>
      <label class="block">
        <span class="text-sm font-semibold">Telefone</span>
        <input
          v-model="form.phone"
          type="tel"
          maxlength="20"
          placeholder="(44) 99999-0000"
          :class="input"
          class="mt-1"
        />
      </label>
      <label v-if="business" class="block sm:col-span-2">
        <span class="text-sm font-semibold">E-mail para avisos</span>
        <input v-model="form.email" type="email" maxlength="254" :class="input" class="mt-1" />
        <span class="mt-1 block text-xs text-ink/50">
          Avisamos aqui quando um cliente agenda, cancela ou remarca. Deixe em branco para não
          receber.
        </span>
      </label>
      <label class="block sm:col-span-2">
        <span class="text-sm font-semibold">Descrição</span>
        <textarea v-model="form.description" maxlength="500" rows="3" :class="input" class="mt-1" />
      </label>
    </div>

    <template v-if="business">
      <ImagePicker
        class="mt-6"
        label="Logo"
        :url="business.logo_url"
        :upload="uploadLogo"
        :remove="removeLogo"
      />
      <label class="mt-6 block">
        <span class="text-sm font-semibold">Endereço da sua página</span>
        <span
          class="mt-1 flex items-center rounded-xl bg-canvas ring-1 ring-ink/10 focus-within:ring-2 focus-within:ring-brand-500"
        >
          <span class="pl-4 text-ink/40">{{ host }}/</span>
          <input
            v-model="form.slug"
            required
            pattern="[a-z0-9\-]{3,60}"
            title="De 3 a 60 letras minúsculas, números ou hífens"
            class="min-w-0 flex-1 bg-transparent py-2.5 pr-4 outline-none"
          />
        </span>
      </label>
      <button
        type="button"
        class="mt-2 inline-flex items-center gap-2 text-sm font-bold text-brand-700"
        @click="copy"
      >
        <component :is="copied ? Check : Copy" class="size-4" />
        {{ copied ? 'Link copiado' : `Copiar ${publicUrl}` }}
      </button>

      <h3 class="mt-6 font-bold">Regras da agenda</h3>
      <div class="mt-3 grid gap-4 sm:grid-cols-2">
        <label v-for="rule in RULES" :key="rule.key" class="block">
          <span class="text-sm font-semibold">{{ rule.label }}</span>
          <span class="mt-1 flex items-center gap-2">
            <input
              v-model.number="form[rule.key]"
              type="number"
              required
              :min="rule.min"
              :max="rule.max"
              :class="input"
              class="w-28"
            />
            <span class="text-sm text-ink/50">{{ rule.unit }}</span>
          </span>
        </label>
      </div>
    </template>

    <p v-if="error" class="mt-4 rounded-xl bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700">
      {{ error }}
    </p>
    <div class="mt-6 flex items-center gap-3">
      <button
        type="submit"
        :disabled="saving"
        class="inline-flex items-center gap-2 rounded-full bg-brand-700 px-5 py-2.5 text-sm font-bold text-white transition hover:bg-brand-800 disabled:opacity-50"
      >
        <LoaderCircle v-if="saving" class="size-4 animate-spin" />
        {{ business ? 'Salvar' : 'Criar estabelecimento' }}
      </button>
      <span v-if="saved" class="text-sm font-semibold text-brand-700">Alterações salvas.</span>
    </div>
  </form>
</template>
