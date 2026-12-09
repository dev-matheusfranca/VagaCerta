<script setup lang="ts">
import { Check, Copy, Download, Megaphone, Printer } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { renderSVG } from 'uqr'
import type { BusinessDetail } from '../api'

const props = defineProps<{ business: BusinessDetail }>()
const emit = defineEmits<{ shared: [] }>()

const url = computed(() => `${location.origin}/${props.business.slug}`)
const qr = computed(() => renderSVG(url.value, { border: 2, ecc: 'M' }))
const copied = ref('')

const texts = computed(() => [
  {
    id: 'instagram',
    label: 'Bio do Instagram',
    text: `✂️ Agende seu horário online, 24h por dia:\n${url.value}`,
  },
  {
    id: 'whatsapp',
    label: 'Mensagem automática do WhatsApp Business',
    text:
      `Olá! Obrigado por falar com a ${props.business.name}. ` +
      `Para marcar, remarcar ou cancelar seu horário sem esperar resposta, use nossa agenda online: ` +
      `${url.value}`,
  },
  {
    id: 'status',
    label: 'Post ou status',
    text:
      `Agora você marca seu horário na ${props.business.name} pelo celular, a qualquer hora, ` +
      `e recebe lembrete antes do atendimento. Se o dia estiver cheio, entre na lista de espera ` +
      `que avisamos quando abrir vaga: ${url.value}`,
  },
])

// O checklist de primeiros passos considera a agenda divulgada depois da primeira cópia ou impressão.
function markShared() {
  localStorage.setItem(`vagacerta:divulgou:${props.business.id}`, '1')
  emit('shared')
}

async function copy(id: string, text: string) {
  await navigator.clipboard.writeText(text)
  copied.value = id
  markShared()
  setTimeout(() => copied.value === id && (copied.value = ''), 2000)
}

function download() {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([qr.value], { type: 'image/svg+xml' }))
  link.download = `qrcode-${props.business.slug}.svg`
  link.click()
  URL.revokeObjectURL(link.href)
  markShared()
}

const escape = (text: string) =>
  text.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]!)

function printPoster() {
  const poster = window.open('', '_blank')
  if (!poster) return
  poster.document.write(`<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
    <title>${escape(props.business.name)}: agende online</title>
    <style>
      body { font-family: system-ui, sans-serif; text-align: center; padding: 48px; color: #0f172a; }
      h1 { font-size: 40px; margin: 0; } h2 { font-size: 28px; font-weight: 600; margin: 12px 0 32px; }
      svg { width: 340px; height: 340px; } p { font-size: 20px; }
    </style></head><body>
    <h1>${escape(props.business.name)}</h1>
    <h2>Agende seu horário pelo celular</h2>
    ${qr.value}
    <p>Aponte a câmera para o código<br><strong>${escape(url.value)}</strong></p>
    <script>onload = () => print()<\/script>
    </body></html>`)
  poster.document.close()
  markShared()
}
</script>

<template>
  <section id="divulgar" class="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-ink/5">
    <h2 class="flex items-center gap-2 text-lg font-bold">
      <Megaphone class="size-5" /> Divulgue sua agenda
    </h2>
    <p class="text-sm text-ink/50">
      Quanto mais clientes usarem o link, menos mensagens para responder e menos horários vazios.
    </p>

    <div class="mt-5 grid gap-6 md:grid-cols-[auto_1fr]">
      <div class="flex flex-col items-center gap-3">
        <div class="size-40 rounded-2xl bg-white p-1 ring-1 ring-ink/10" v-html="qr" />
        <div class="flex gap-2">
          <button
            class="inline-flex items-center gap-1.5 rounded-full bg-canvas px-3 py-1.5 text-xs font-bold transition hover:bg-brand-50"
            @click="download"
          >
            <Download class="size-3.5" /> Baixar
          </button>
          <button
            class="inline-flex items-center gap-1.5 rounded-full bg-canvas px-3 py-1.5 text-xs font-bold transition hover:bg-brand-50"
            @click="printPoster"
          >
            <Printer class="size-3.5" /> Imprimir cartaz
          </button>
        </div>
      </div>

      <div class="min-w-0 space-y-3">
        <div class="flex items-center gap-2 rounded-2xl bg-canvas p-2 pl-4">
          <span class="min-w-0 flex-1 truncate font-semibold">{{ url }}</span>
          <button
            class="inline-flex shrink-0 items-center gap-1.5 rounded-full bg-brand-700 px-4 py-2 text-sm font-bold text-white transition hover:bg-brand-800"
            @click="copy('link', url)"
          >
            <component :is="copied === 'link' ? Check : Copy" class="size-4" />
            {{ copied === 'link' ? 'Copiado' : 'Copiar link' }}
          </button>
        </div>
        <div v-for="item in texts" :key="item.id" class="rounded-2xl bg-canvas p-4">
          <div class="flex items-center justify-between gap-2">
            <p class="text-sm font-bold">{{ item.label }}</p>
            <button
              class="inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold text-brand-700 transition hover:bg-brand-50"
              @click="copy(item.id, item.text)"
            >
              <component :is="copied === item.id ? Check : Copy" class="size-3.5" />
              {{ copied === item.id ? 'Copiado' : 'Copiar' }}
            </button>
          </div>
          <p class="mt-1 text-sm whitespace-pre-line text-ink/60">{{ item.text }}</p>
        </div>
      </div>
    </div>
  </section>
</template>
