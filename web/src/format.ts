import { Leaf, Scissors, Sparkles, Stethoscope, Store } from 'lucide-vue-next'

export const CATEGORIES = {
  barbearia: { label: 'Barbearia', icon: Scissors, tone: 'from-slate-600 to-slate-900' },
  beleza: { label: 'Beleza', icon: Sparkles, tone: 'from-rose-400 to-fuchsia-600' },
  saude: { label: 'Saúde', icon: Stethoscope, tone: 'from-sky-400 to-brand-700' },
  'bem-estar': { label: 'Bem-estar', icon: Leaf, tone: 'from-brand-400 to-emerald-700' },
}

export function category(key: string) {
  return (
    CATEGORIES[key as keyof typeof CATEGORIES] ?? {
      label: key,
      icon: Store,
      tone: 'from-brand-500 to-brand-800',
    }
  )
}

export function currency(cents: number) {
  return (cents / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
}

export function price(cents: number) {
  return cents === 0 ? 'Grátis' : currency(cents)
}

export function plural(count: number, one: string, many = `${one}s`) {
  return `${count} ${count === 1 ? one : many}`
}

export function time(iso: string, timeZone: string) {
  return new Date(iso).toLocaleTimeString('pt-BR', { timeZone, hour: '2-digit', minute: '2-digit' })
}

export function longDate(iso: string, timeZone: string) {
  return new Date(iso).toLocaleDateString('pt-BR', {
    timeZone,
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  })
}

/** "11987654321" ou "+5511987654321" vira "(11) 98765-4321", também enquanto a pessoa digita. */
export function maskPhone(value: string) {
  const digits = value
    .replace(/\D/g, '')
    .replace(/^55(?=\d{10,11}$)/, '')
    .slice(0, 11)
  if (digits.length <= 2) return digits && `(${digits}`
  const split = digits.length === 11 ? 7 : 6
  const rest = digits.length > split ? `-${digits.slice(split)}` : ''
  return `(${digits.slice(0, 2)}) ${digits.slice(2, split)}${rest}`
}

/** Data e hora de parede no fuso do estabelecimento, em ISO com o deslocamento (ex.: -03:00). */
export function zonedIso(date: string, clock: string, timeZone: string) {
  const offset = new Intl.DateTimeFormat('en-US', { timeZone, timeZoneName: 'longOffset' })
    .formatToParts(new Date(`${date}T12:00:00Z`))
    .find((part) => part.type === 'timeZoneName')!
    .value.slice(3)
  return `${date}T${clock}:00${offset || '+00:00'}`
}

export function initials(name: string) {
  return name
    .replace(/^Dra?\.\s/, '')
    .split(' ')
    .slice(0, 2)
    .map((part) => part[0])
    .join('')
}
