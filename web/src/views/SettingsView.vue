<script setup lang="ts">
import { ArrowLeft } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { settingsApi, type BusinessDetail } from '../api'
import { keycloak } from '../auth'
import BusinessForm from '../components/BusinessForm.vue'
import ProfessionalsCard from '../components/ProfessionalsCard.vue'
import ServicesCard from '../components/ServicesCard.vue'

const router = useRouter()
const business = ref<BusinessDetail>()

onMounted(async () => {
  if (!keycloak.authenticated) return keycloak.login({ redirectUri: location.href })
  try {
    business.value = await settingsApi.myBusiness()
  } catch {
    // Sem estabelecimento, o painel mostra o cadastro.
    await router.replace({ name: 'painel' })
  }
})
</script>

<template>
  <div v-if="business">
    <section class="relative overflow-hidden bg-brand-950 text-white">
      <div
        class="pointer-events-none absolute -top-32 right-0 size-96 rounded-full bg-brand-500/25 blur-3xl"
      />
      <div class="relative mx-auto max-w-4xl px-4 pt-8 pb-24 sm:px-6">
        <RouterLink
          :to="{ name: 'painel' }"
          class="inline-flex items-center gap-2 text-sm font-semibold text-brand-100/70 hover:text-white"
        >
          <ArrowLeft class="size-4" /> Voltar ao painel
        </RouterLink>
        <p class="mt-4 text-sm font-semibold text-amber-400">Configurações</p>
        <h1 class="text-2xl font-extrabold tracking-tight sm:text-3xl">{{ business.name }}</h1>
      </div>
    </section>

    <div class="relative mx-auto -mt-14 max-w-4xl space-y-6 px-4 pb-16 sm:px-6">
      <BusinessForm :business="business" @saved="Object.assign(business, $event)" />
      <ServicesCard :business-id="business.id" :services="business.services" />
      <ProfessionalsCard :business-id="business.id" :professionals="business.professionals" />
    </div>
  </div>

  <div v-else class="mx-auto max-w-4xl px-4 py-24 sm:px-6">
    <div class="h-64 animate-pulse rounded-3xl bg-white" />
  </div>
</template>
