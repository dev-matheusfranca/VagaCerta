<script setup lang="ts">
import { CircleCheck, CircleDashed, LifeBuoy, Rocket } from 'lucide-vue-next'
import { computed } from 'vue'
import type { BusinessDetail } from '../api'
import { supportLink } from '../config'

const props = defineProps<{ business: BusinessDetail; shared: boolean }>()

const settings = { name: 'settings' }
const steps = computed(() => {
  const b = props.business
  return [
    { label: 'Cadastre seus serviços, com duração e preço', done: b.services.length > 0, to: settings },
    { label: 'Cadastre quem atende', done: b.professionals.length > 0, to: settings },
    {
      label: 'Defina o expediente de cada profissional',
      done: b.professionals.some((p) => p.working_hours.length > 0),
      to: settings,
    },
    { label: 'Informe o telefone e o e-mail para avisos', done: !!b.phone && !!b.email, to: settings },
    { label: 'Envie o logo do estabelecimento', done: !!b.logo_url, to: settings },
    { label: 'Divulgue o link da agenda', done: props.shared, to: { hash: '#divulgar' } },
  ]
})
const done = computed(() => steps.value.filter((s) => s.done).length)
</script>

<template>
  <section
    v-if="done < steps.length"
    class="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-ink/5"
    aria-labelledby="primeiros-passos"
  >
    <div class="flex flex-wrap items-start justify-between gap-4">
      <div>
        <h2 id="primeiros-passos" class="flex items-center gap-2 text-lg font-bold">
          <Rocket class="size-5" /> Primeiros passos
        </h2>
        <p class="text-sm text-ink/50">
          {{ done }} de {{ steps.length }} feitos. Com tudo pronto, seus clientes já podem agendar.
        </p>
      </div>
      <a
        :href="supportLink('Preciso de ajuda para configurar o VagaCerta')"
        target="_blank"
        rel="noopener"
        class="inline-flex items-center gap-2 rounded-full bg-canvas px-4 py-2 text-sm font-bold transition hover:bg-brand-50"
      >
        <LifeBuoy class="size-4" /> Ajudo você a configurar
      </a>
    </div>
    <div class="mt-4 h-2 overflow-hidden rounded-full bg-canvas">
      <div
        class="h-full rounded-full bg-brand-600 transition-all"
        :style="{ width: `${(done / steps.length) * 100}%` }"
      />
    </div>
    <ul class="mt-4 grid gap-2 sm:grid-cols-2">
      <li v-for="step in steps" :key="step.label">
        <RouterLink
          :to="step.to"
          :class="step.done ? 'text-ink/40 line-through' : 'font-semibold hover:bg-brand-50'"
          class="flex items-center gap-3 rounded-2xl bg-canvas p-3 text-sm transition"
        >
          <CircleCheck v-if="step.done" class="size-5 shrink-0 text-brand-600" />
          <CircleDashed v-else class="size-5 shrink-0 text-ink/30" />
          {{ step.label }}
        </RouterLink>
      </li>
    </ul>
  </section>
</template>
