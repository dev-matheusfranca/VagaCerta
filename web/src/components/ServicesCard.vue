<script setup lang="ts">
import { LoaderCircle, Plus, Scissors, Trash2 } from 'lucide-vue-next'
import { ref } from 'vue'
import { ApiError, settingsApi, type Service } from '../api'

const props = defineProps<{ businessId: string; services: Service[] }>()

// O preço é editado em reais e guardado em centavos.
const rows = ref(props.services.map((s) => ({ ...s, price: s.price_cents / 100 })))
const saving = ref('')
const error = ref('')

function add() {
  rows.value.push({ id: '', name: '', duration_minutes: 30, price_cents: 0, price: 0 })
}

async function save(row: (typeof rows.value)[number]) {
  saving.value = row.id || 'new'
  error.value = ''
  const data = {
    name: row.name,
    duration_minutes: row.duration_minutes,
    price_cents: Math.round(row.price * 100),
  }
  try {
    const saved = row.id
      ? await settingsApi.updateService(props.businessId, row.id, data)
      : await settingsApi.createService(props.businessId, data)
    Object.assign(row, saved)
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : 'Não foi possível salvar o serviço'
  } finally {
    saving.value = ''
  }
}

async function remove(row: (typeof rows.value)[number]) {
  if (row.id) {
    if (!confirm(`Remover o serviço ${row.name}?`)) return
    await settingsApi.deleteService(props.businessId, row.id)
  }
  rows.value.splice(rows.value.indexOf(row), 1)
}

const input =
  'rounded-xl bg-canvas px-3 py-2 ring-1 ring-ink/10 outline-none focus:ring-2 focus:ring-brand-500'
</script>

<template>
  <section class="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-ink/5">
    <h2 class="flex items-center gap-2 text-lg font-bold"><Scissors class="size-5" /> Serviços</h2>
    <p class="text-sm text-ink/50">O que o cliente escolhe ao agendar, com duração e preço.</p>

    <ul class="mt-5 space-y-2">
      <li v-for="(row, i) in rows" :key="row.id || i">
        <form
          class="flex flex-wrap items-end gap-2 rounded-2xl bg-canvas/60 p-3"
          @submit.prevent="save(row)"
        >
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
          <label>
            <span class="block text-xs font-semibold text-ink/60">Duração (min)</span>
            <input
              v-model.number="row.duration_minutes"
              type="number"
              required
              min="1"
              max="480"
              :class="input"
              class="w-28"
            />
          </label>
          <label>
            <span class="block text-xs font-semibold text-ink/60">Preço (R$)</span>
            <input
              v-model.number="row.price"
              type="number"
              required
              min="0"
              step="0.01"
              :class="input"
              class="w-28"
            />
          </label>
          <button
            type="submit"
            :disabled="saving === (row.id || 'new')"
            class="inline-flex items-center gap-2 rounded-full bg-brand-700 px-4 py-2 text-sm font-bold text-white transition hover:bg-brand-800 disabled:opacity-50"
          >
            <LoaderCircle v-if="saving === (row.id || 'new')" class="size-4 animate-spin" />
            {{ row.id ? 'Salvar' : 'Adicionar' }}
          </button>
          <button
            type="button"
            class="grid size-9 place-items-center rounded-xl text-ink/40 hover:bg-rose-50 hover:text-rose-600"
            :aria-label="`Remover o serviço ${row.name}`"
            @click="remove(row)"
          >
            <Trash2 class="size-4" />
          </button>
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
      <Plus class="size-4" /> Novo serviço
    </button>
  </section>
</template>
