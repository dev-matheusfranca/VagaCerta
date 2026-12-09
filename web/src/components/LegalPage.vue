<script setup lang="ts">
import { LEGAL_UPDATED_AT } from '../config'

defineProps<{ title: string }>()
</script>

<template>
  <article class="mx-auto max-w-3xl px-4 py-12 sm:px-6">
    <p class="text-sm font-bold tracking-wider text-brand-600 uppercase">VagaCerta</p>
    <h1 class="mt-2 text-3xl font-extrabold tracking-tight">{{ title }}</h1>
    <p class="mt-2 text-sm text-ink/50">Última atualização: {{ LEGAL_UPDATED_AT }}</p>
    <div
      class="legal mt-8 space-y-4 leading-relaxed text-ink/80 [&_a]:font-semibold [&_a]:text-brand-700 [&_a]:underline [&_h2]:pt-4 [&_h2]:text-xl [&_h2]:font-bold [&_h2]:text-ink [&_li]:ml-5 [&_li]:list-disc"
    >
      <slot />
    </div>
  </article>
</template>
