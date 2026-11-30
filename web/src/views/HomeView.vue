<script setup lang="ts">
import {
  ArrowRight,
  BellRing,
  Check,
  ChevronDown,
  Clock,
  LayoutDashboard,
  Link,
  MessageCircle,
  ShieldCheck,
  Users,
} from 'lucide-vue-next'
import { register } from '../auth'

const preview = [
  { time: '09:00', state: 'taken' },
  { time: '09:30', state: 'free' },
  { time: '10:00', state: 'taken' },
  { time: '10:30', state: 'free' },
  { time: '11:00', state: 'released' },
  { time: '11:30', state: 'free' },
  { time: '14:00', state: 'taken' },
  { time: '14:30', state: 'free' },
  { time: '15:00', state: 'free' },
] as const

const slotStyle = {
  taken: 'bg-slate-100 text-ink/30 line-through',
  free: 'bg-brand-50 text-brand-700 ring-1 ring-brand-200',
  released: 'bg-amber-400 text-brand-950 shadow-md shadow-amber-500/30',
}

const steps = [
  {
    title: 'Crie sua conta',
    text: 'Cadastre seus serviços, preços, profissionais e os horários de trabalho de cada um.',
  },
  {
    title: 'Divulgue seu link',
    text: 'Seu estabelecimento ganha uma página própria. Coloque na bio do Instagram e no WhatsApp.',
  },
  {
    title: 'Receba agendamentos',
    text: 'O cliente escolhe serviço, profissional e horário sozinho. Você acompanha tudo no painel.',
  },
]

const features = [
  {
    icon: BellRing,
    title: 'Lista de espera que trabalha sozinha',
    text: 'Quando alguém cancela, a vaga vai para o próximo da fila, que tem 15 minutos para confirmar. Nada de cadeira vazia.',
  },
  {
    icon: ShieldCheck,
    title: 'Nunca dois clientes no mesmo horário',
    text: 'Mesmo com várias pessoas agendando ao mesmo tempo, cada horário fica com um cliente só.',
  },
  {
    icon: MessageCircle,
    title: 'Lembretes por e-mail e WhatsApp',
    text: 'O cliente recebe a confirmação e um lembrete antes do horário. Menos faltas, sem você mandar mensagem.',
  },
  {
    icon: LayoutDashboard,
    title: 'Painel com os números que importam',
    text: 'Agenda do dia, faltas, ocupação da agenda e receita prevista, tudo numa tela.',
  },
  {
    icon: Link,
    title: 'Link próprio para a bio',
    text: 'Um endereço com o nome do seu negócio, pronto para o Instagram, o Google e o WhatsApp.',
  },
  {
    icon: Clock,
    title: 'Agenda aberta 24 horas',
    text: 'O cliente marca à noite, no fim de semana ou no feriado, sem esperar você responder.',
  },
]

const included = [
  'Página de agendamento com link próprio',
  'Lista de espera automática',
  'Lembretes por e-mail e WhatsApp',
  'Painel com faltas, ocupação e receita',
]

const plans = [
  { name: 'Solo', price: 49, team: '1 profissional', featured: false },
  { name: 'Equipe', price: 99, team: 'Até 5 profissionais', featured: true },
]

const faq = [
  {
    question: 'Preciso de cartão de crédito para testar?',
    answer: 'Não. Você usa tudo por 14 dias sem cadastrar cartão e só assina se gostar.',
  },
  {
    question: 'Meu cliente precisa baixar aplicativo ou criar conta?',
    answer: 'Não. Ele abre o seu link, escolhe o horário e informa nome e contato. Leva menos de um minuto.',
  },
  {
    question: 'Como funciona a lista de espera?',
    answer:
      'Se o dia estiver cheio, o cliente entra na fila. Quando alguém cancela, o primeiro da fila recebe o aviso e tem 15 minutos para ficar com a vaga; se não confirmar, ela passa para o próximo.',
  },
  {
    question: 'Posso cancelar quando quiser?',
    answer: 'Pode. A assinatura é mensal, sem fidelidade e sem multa.',
  },
  {
    question: 'Serve para salão com mais de um profissional?',
    answer: 'Sim. Cada profissional tem os próprios horários, e o cliente escolhe com quem quer ser atendido.',
  },
]
</script>

<template>
  <section class="relative overflow-hidden bg-brand-950 text-white">
    <div
      class="pointer-events-none absolute -top-40 -right-32 size-144 rounded-full bg-brand-500/25 blur-3xl"
    />
    <div
      class="pointer-events-none absolute -bottom-48 -left-24 size-112 rounded-full bg-amber-400/10 blur-3xl"
    />

    <div
      class="relative mx-auto grid max-w-6xl items-center gap-14 px-4 pt-16 pb-24 sm:px-6 lg:grid-cols-[1.15fr_1fr] lg:pt-24 lg:pb-32"
    >
      <div>
        <span
          class="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-semibold text-brand-200"
        >
          <span class="size-1.5 rounded-full bg-amber-400" />
          Para barbearias e salões
        </span>
        <h1
          class="mt-6 text-4xl leading-[1.08] font-extrabold tracking-tight text-balance sm:text-5xl lg:text-6xl"
        >
          Agenda cheia, <span class="text-amber-400">sem viver</span> no WhatsApp.
        </h1>
        <p class="mt-5 max-w-xl text-lg text-brand-100/75">
          Seus clientes marcam sozinhos pelo seu link, recebem lembrete e, se alguém desmarcar, a
          vaga vai direto para quem está na lista de espera.
        </p>
        <div class="mt-8 flex flex-wrap items-center gap-3">
          <button
            type="button"
            class="inline-flex items-center gap-2 rounded-full bg-amber-400 px-6 py-3 font-bold text-brand-950 shadow-lg shadow-amber-500/20 transition hover:-translate-y-0.5 hover:bg-amber-300"
            @click="register"
          >
            Criar conta grátis <ArrowRight class="size-4" />
          </button>
          <a
            href="#como-funciona"
            class="rounded-full px-5 py-3 font-semibold text-brand-100 ring-1 ring-white/20 transition hover:bg-white/10"
          >
            Ver como funciona
          </a>
        </div>
        <p class="mt-4 text-sm text-brand-100/60">14 dias grátis, sem cartão de crédito.</p>
      </div>

      <div class="relative mx-auto w-full max-w-md" aria-hidden="true">
        <div class="absolute inset-0 -rotate-3 rounded-3xl bg-brand-500/30" />
        <div class="relative rounded-3xl bg-white p-6 text-ink shadow-2xl">
          <div class="flex items-center justify-between">
            <div>
              <p class="text-xs font-semibold tracking-wider text-ink/40 uppercase">Terça-feira</p>
              <p class="text-lg font-bold">Barbearia Navalha de Ouro</p>
            </div>
            <span
              class="shrink-0 rounded-full bg-brand-50 px-3 py-1 text-xs font-bold whitespace-nowrap text-brand-700"
            >
              6 livres
            </span>
          </div>
          <div class="mt-5 grid grid-cols-3 gap-2">
            <span
              v-for="slot in preview"
              :key="slot.time"
              :class="slotStyle[slot.state]"
              class="relative rounded-xl py-2.5 text-center text-sm font-semibold"
            >
              {{ slot.time }}
              <span v-if="slot.state === 'released'" class="absolute -top-1 -right-1 flex size-3">
                <span class="absolute size-full animate-ping rounded-full bg-amber-400 opacity-75" />
                <span class="relative size-3 rounded-full bg-amber-500 ring-2 ring-white" />
              </span>
            </span>
          </div>
          <div class="mt-5 flex items-center gap-3 rounded-2xl bg-amber-50 p-3 text-sm">
            <span
              class="grid size-9 shrink-0 place-items-center rounded-xl bg-amber-400 text-brand-950"
            >
              <BellRing class="size-4" />
            </span>
            <p>
              <strong>Vaga das 11:00 repassada</strong><br />
              <span class="text-ink/60">Um cliente cancelou e a Ana, da lista de espera, ficou com o horário.</span>
            </p>
          </div>
        </div>
      </div>
    </div>
  </section>

  <section id="como-funciona" class="relative mx-auto -mt-12 max-w-6xl scroll-mt-20 px-4 sm:px-6">
    <div class="rounded-3xl bg-white p-6 shadow-xl shadow-ink/5 ring-1 ring-ink/5 sm:p-8">
      <h2 class="text-sm font-bold tracking-wider text-brand-600 uppercase">Como funciona</h2>
      <ol class="mt-6 grid gap-6 sm:grid-cols-3">
        <li v-for="(step, i) in steps" :key="step.title" class="flex gap-4">
          <span
            class="grid size-11 shrink-0 place-items-center rounded-2xl bg-brand-700 text-lg font-extrabold text-white"
          >
            {{ i + 1 }}
          </span>
          <div>
            <h3 class="font-bold">{{ step.title }}</h3>
            <p class="mt-1 text-sm text-ink/60">{{ step.text }}</p>
          </div>
        </li>
      </ol>
    </div>
  </section>

  <section class="mx-auto max-w-6xl px-4 py-20 sm:px-6">
    <p class="text-sm font-bold tracking-wider text-brand-600 uppercase">Por que o VagaCerta</p>
    <h2 class="mt-1 max-w-2xl text-3xl font-extrabold tracking-tight text-balance">
      Menos cadeira vazia, menos mensagem para responder.
    </h2>
    <div class="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
      <div
        v-for="feature in features"
        :key="feature.title"
        class="rounded-3xl bg-white p-6 ring-1 ring-ink/5"
      >
        <span class="grid size-11 place-items-center rounded-2xl bg-brand-50 text-brand-700">
          <component :is="feature.icon" class="size-5" />
        </span>
        <h3 class="mt-4 font-bold">{{ feature.title }}</h3>
        <p class="mt-1.5 text-sm text-ink/60">{{ feature.text }}</p>
      </div>
    </div>
  </section>

  <section id="precos" class="scroll-mt-20 bg-white py-20">
    <div class="mx-auto max-w-6xl px-4 sm:px-6">
      <div class="text-center">
        <p class="text-sm font-bold tracking-wider text-brand-600 uppercase">Preços</p>
        <h2 class="mt-1 text-3xl font-extrabold tracking-tight">Simples, sem taxa por agendamento</h2>
        <p class="mt-3 text-ink/60">14 dias grátis em qualquer plano, sem cartão de crédito.</p>
      </div>
      <div class="mx-auto mt-10 grid max-w-3xl gap-5 sm:grid-cols-2">
        <div
          v-for="plan in plans"
          :key="plan.name"
          :class="
            plan.featured
              ? 'bg-brand-950 text-white shadow-2xl shadow-brand-900/20'
              : 'bg-canvas ring-1 ring-ink/5'
          "
          class="relative flex flex-col rounded-3xl p-7"
        >
          <span
            v-if="plan.featured"
            class="absolute -top-3 right-6 rounded-full bg-amber-400 px-3 py-1 text-xs font-bold text-brand-950"
          >
            Mais escolhido
          </span>
          <h3 class="text-lg font-bold">{{ plan.name }}</h3>
          <p :class="plan.featured ? 'text-brand-100/70' : 'text-ink/60'" class="text-sm">
            <Users class="mr-1 inline size-4 align-[-3px]" />{{ plan.team }}
          </p>
          <p class="mt-5">
            <span class="text-4xl font-extrabold tracking-tight">R$ {{ plan.price }}</span>
            <span :class="plan.featured ? 'text-brand-100/70' : 'text-ink/50'">/mês</span>
          </p>
          <ul class="mt-6 space-y-2.5 text-sm">
            <li v-for="item in included" :key="item" class="flex gap-2">
              <Check
                :class="plan.featured ? 'text-amber-400' : 'text-brand-600'"
                class="mt-0.5 size-4 shrink-0"
              />
              {{ item }}
            </li>
          </ul>
          <button
            type="button"
            :class="
              plan.featured
                ? 'bg-amber-400 text-brand-950 hover:bg-amber-300'
                : 'bg-brand-700 text-white hover:bg-brand-800'
            "
            class="mt-8 rounded-full py-3 font-bold transition"
            @click="register"
          >
            Começar teste grátis
          </button>
        </div>
      </div>
    </div>
  </section>

  <section class="mx-auto max-w-3xl px-4 py-20 sm:px-6">
    <h2 class="text-center text-3xl font-extrabold tracking-tight">Perguntas frequentes</h2>
    <div class="mt-8 space-y-3">
      <details
        v-for="item in faq"
        :key="item.question"
        class="group rounded-2xl bg-white ring-1 ring-ink/5 open:ring-brand-200"
      >
        <summary
          class="flex cursor-pointer list-none items-center justify-between gap-4 p-5 font-semibold [&::-webkit-details-marker]:hidden"
        >
          {{ item.question }}
          <ChevronDown class="size-5 shrink-0 text-ink/40 transition group-open:rotate-180" />
        </summary>
        <p class="-mt-1 px-5 pb-5 text-ink/65">{{ item.answer }}</p>
      </details>
    </div>
  </section>

  <section class="px-4 pb-20 sm:px-6">
    <div
      class="relative mx-auto max-w-6xl overflow-hidden rounded-3xl bg-brand-950 px-6 py-14 text-center text-white"
    >
      <div
        class="pointer-events-none absolute -top-24 left-1/2 size-96 -translate-x-1/2 rounded-full bg-brand-500/25 blur-3xl"
      />
      <h2 class="relative text-3xl font-extrabold tracking-tight text-balance">
        Coloque sua agenda no ar hoje.
      </h2>
      <p class="relative mt-3 text-brand-100/70">Leva poucos minutos e os primeiros 14 dias são por nossa conta.</p>
      <div class="relative mt-8 flex flex-wrap justify-center gap-3">
        <button
          type="button"
          class="inline-flex items-center gap-2 rounded-full bg-amber-400 px-6 py-3 font-bold text-brand-950 shadow-lg shadow-amber-500/20 transition hover:-translate-y-0.5 hover:bg-amber-300"
          @click="register"
        >
          Criar conta grátis <ArrowRight class="size-4" />
        </button>
        <RouterLink
          :to="{ name: 'painel' }"
          class="rounded-full px-6 py-3 font-semibold text-brand-100 ring-1 ring-white/20 transition hover:bg-white/10"
        >
          Já tenho conta
        </RouterLink>
      </div>
    </div>
  </section>
</template>
