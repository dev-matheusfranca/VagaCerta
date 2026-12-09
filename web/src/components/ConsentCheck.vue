<script setup lang="ts">
defineProps<{ businessName: string }>()
</script>

<template>
  <label class="flex items-start gap-2.5 text-xs leading-relaxed font-normal text-ink/60">
    <input type="checkbox" required class="mt-0.5 size-4 shrink-0 accent-brand-700" />
    <span>
      Li e concordo com os
      <a href="/termos" target="_blank" class="font-semibold text-brand-700 underline">Termos de uso</a>
      e a
      <a href="/privacidade" target="_blank" class="font-semibold text-brand-700 underline">
        Política de privacidade</a
      >. Meus dados vão para {{ businessName }} e servem só para este agendamento e os avisos dele.
    </span>
  </label>
</template>
