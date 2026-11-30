<script setup lang="ts">
import { ArrowRight, MapPin } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { api, type Business } from '../api'
import { category } from '../format'

const businesses = ref<Business[]>()
const error = ref('')

onMounted(async () => {
  try {
    businesses.value = await api.businesses()
  } catch {
    error.value = 'Não foi possível carregar os estabelecimentos. Tente de novo em instantes.'
  }
})
</script>

<template>
  <section class="mx-auto max-w-6xl px-4 py-16 sm:px-6">
    <p class="text-sm font-bold tracking-wider text-brand-600 uppercase">Agende agora</p>
    <h1 class="mt-1 text-3xl font-extrabold tracking-tight">Estabelecimentos</h1>

    <p v-if="error" class="mt-8 rounded-2xl bg-rose-50 p-4 text-rose-700">{{ error }}</p>
    <div v-else-if="!businesses" class="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
      <div v-for="i in 4" :key="i" class="h-72 animate-pulse rounded-3xl bg-white" />
    </div>
    <div v-else class="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
      <RouterLink
        v-for="business in businesses"
        :key="business.id"
        :to="{ name: 'business', params: { id: business.id } }"
        class="group flex flex-col overflow-hidden rounded-3xl bg-white ring-1 ring-ink/5 transition hover:-translate-y-1 hover:shadow-xl hover:shadow-brand-900/10"
      >
        <div
          :class="category(business.category).tone"
          class="relative grid h-28 place-items-center bg-linear-to-br text-white"
        >
          <component
            :is="category(business.category).icon"
            class="size-10 opacity-90 transition group-hover:scale-110"
            :stroke-width="1.75"
          />
          <span
            class="absolute top-3 left-3 rounded-full bg-white/20 px-2.5 py-0.5 text-xs font-semibold backdrop-blur"
          >
            {{ category(business.category).label }}
          </span>
        </div>
        <div class="flex flex-1 flex-col p-5">
          <h2 class="leading-snug font-bold">{{ business.name }}</h2>
          <p class="mt-1.5 line-clamp-2 text-sm text-ink/60">{{ business.description }}</p>
          <p class="mt-4 flex items-start gap-1.5 text-xs text-ink/50">
            <MapPin class="mt-px size-3.5 shrink-0" />{{ business.address }}
          </p>
          <span
            class="mt-auto inline-flex items-center gap-1.5 pt-5 text-sm font-bold text-brand-700"
          >
            Ver horários
            <ArrowRight class="size-4 transition group-hover:translate-x-1" />
          </span>
        </div>
      </RouterLink>
    </div>
  </section>
</template>
