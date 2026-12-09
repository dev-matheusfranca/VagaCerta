import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import { keycloak } from './auth'
import './style.css'
import AssistantView from './views/AssistantView.vue'
import BookingView from './views/BookingView.vue'
import BusinessesView from './views/BusinessesView.vue'
import BusinessView from './views/BusinessView.vue'
import HomeView from './views/HomeView.vue'
import OfferView from './views/OfferView.vue'
import PainelView from './views/PainelView.vue'
import PrivacyView from './views/PrivacyView.vue'
import SettingsView from './views/SettingsView.vue'
import TermsView from './views/TermsView.vue'

// Processa o retorno do login antes de o roteador ler a URL.
await keycloak.init({ pkceMethod: 'S256', checkLoginIframe: false })

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'home', component: HomeView },
    { path: '/estabelecimentos', name: 'businesses', component: BusinessesView },
    { path: '/estabelecimentos/:id', name: 'business', component: BusinessView, props: true },
    { path: '/agendamentos/:id', name: 'booking', component: BookingView, props: true },
    { path: '/ofertas/:id', name: 'offer', component: OfferView, props: true },
    { path: '/painel', name: 'painel', component: PainelView },
    { path: '/assistente', name: 'assistant', component: AssistantView },
    { path: '/painel/configuracoes', name: 'settings', component: SettingsView },
    { path: '/termos', name: 'terms', component: TermsView },
    { path: '/privacidade', name: 'privacy', component: PrivacyView },
    // Por último: o endereço público do estabelecimento não pode engolir as outras rotas.
    { path: '/:slug', name: 'business-page', component: BusinessView, props: true },
  ],
  scrollBehavior: (to) => (to.hash ? { el: to.hash, behavior: 'smooth' } : { top: 0 }),
})

createApp(App).use(router).mount('#app')
