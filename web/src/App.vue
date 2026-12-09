<script setup lang="ts">
import { BotMessageSquare, CalendarCheck, LayoutDashboard } from 'lucide-vue-next'
import { ref } from 'vue'
import { assistantOnline } from './api'
import { keycloak, register } from './auth'
import { SUPPORT_EMAIL } from './config'

const assistant = ref(false)
void assistantOnline.then((online) => (assistant.value = online))
</script>

<template>
  <div class="flex min-h-dvh flex-col">
    <header class="sticky top-0 z-30 border-b border-ink/5 bg-white/75 backdrop-blur-lg">
      <div class="mx-auto flex h-16 max-w-6xl items-center justify-between gap-2 px-4 sm:px-6">
        <RouterLink to="/" class="flex shrink-0 items-center gap-2.5">
          <span
            class="grid size-9 place-items-center rounded-xl bg-linear-to-br from-brand-500 to-brand-800 text-white shadow-lg shadow-brand-800/25"
          >
            <CalendarCheck class="size-5" :stroke-width="2.25" />
          </span>
          <span class="hidden text-lg font-extrabold tracking-tight min-[400px]:inline">
            Vaga<span class="text-brand-600">Certa</span>
          </span>
        </RouterLink>
        <nav class="flex items-center gap-1">
          <RouterLink
            v-if="assistant"
            :to="{ name: 'assistant' }"
            aria-label="Assistente"
            class="inline-flex items-center gap-2 rounded-full px-3 py-2 text-sm font-semibold text-ink/70 transition hover:bg-brand-50 hover:text-brand-700 sm:px-4"
          >
            <BotMessageSquare class="size-4" />
            <span class="hidden sm:inline">Assistente</span>
          </RouterLink>
          <RouterLink
            v-if="keycloak.authenticated"
            :to="{ name: 'painel' }"
            class="inline-flex items-center gap-2 rounded-full bg-brand-50 px-4 py-2 text-sm font-semibold text-brand-700 transition hover:bg-brand-100"
          >
            <LayoutDashboard class="size-4" /> Área do estabelecimento
          </RouterLink>
          <template v-else>
            <RouterLink
              :to="{ name: 'painel' }"
              class="rounded-full px-3 py-2 text-sm font-semibold text-ink/70 transition hover:bg-brand-50 hover:text-brand-700 sm:px-4"
            >
              Entrar
            </RouterLink>
            <button
              type="button"
              class="rounded-full bg-brand-700 px-4 py-2 text-sm font-bold whitespace-nowrap text-white shadow-md shadow-brand-700/20 transition hover:bg-brand-800"
              @click="register"
            >
              Criar conta
            </button>
          </template>
        </nav>
      </div>
    </header>

    <main class="flex-1">
      <RouterView />
    </main>

    <footer class="border-t border-ink/5 bg-white">
      <div
        class="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 text-sm sm:flex-row sm:items-start sm:justify-between sm:px-6"
      >
        <div>
          <p class="text-lg font-extrabold tracking-tight">
            Vaga<span class="text-brand-600">Certa</span>
          </p>
          <p class="mt-1 max-w-xs text-ink/55">
            Agenda online para barbearias e salões, com lista de espera e lembretes automáticos.
          </p>
        </div>
        <nav class="flex flex-wrap gap-x-6 gap-y-2 font-semibold text-ink/70" aria-label="Rodapé">
          <RouterLink :to="{ name: 'home', hash: '#precos' }" class="hover:text-brand-700">
            Preços
          </RouterLink>
          <RouterLink :to="{ name: 'painel' }" class="hover:text-brand-700">Entrar</RouterLink>
          <button type="button" class="hover:text-brand-700" @click="register">Criar conta</button>
          <RouterLink :to="{ name: 'terms' }" class="hover:text-brand-700">Termos de uso</RouterLink>
          <RouterLink :to="{ name: 'privacy' }" class="hover:text-brand-700">
            Privacidade
          </RouterLink>
          <a :href="`mailto:${SUPPORT_EMAIL}`" class="hover:text-brand-700">{{ SUPPORT_EMAIL }}</a>
        </nav>
      </div>
      <p class="border-t border-ink/5 py-4 text-center text-xs text-ink/40">
        © {{ new Date().getFullYear() }} VagaCerta
      </p>
    </footer>
  </div>
</template>
