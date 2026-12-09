// Dados da empresa nas páginas legais: preencher quando o CNPJ for aberto.
export const COMPANY = {
  legalName: '[razão social a definir]',
  cnpj: '[CNPJ a definir]',
  city: '[cidade/UF a definir]',
}
export const LEGAL_UPDATED_AT = '9 de dezembro de 2026'
export const SUPPORT_EMAIL = 'contato@vagacerta.com.br'
export const PRIVACY_EMAIL = 'privacidade@vagacerta.com.br'

// WhatsApp do suporte, só dígitos com o 55 (ex.: 5511987654321), definido no build do front.
const supportWhatsapp: string = import.meta.env.VITE_SUPPORT_WHATSAPP ?? ''

export function supportLink(message: string) {
  return supportWhatsapp
    ? `https://wa.me/${supportWhatsapp}?text=${encodeURIComponent(message)}`
    : `mailto:${SUPPORT_EMAIL}?subject=${encodeURIComponent(message)}`
}
