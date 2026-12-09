import { authorization } from './auth'

export interface WorkingHours {
  weekday: number
  start: string
  end: string
}

export interface Professional {
  id: string
  name: string
  specialty: string
  working_hours: WorkingHours[]
  photo_url: string | null
}

export interface Service {
  id: string
  name: string
  duration_minutes: number
  price_cents: number
}

export interface Business {
  id: string
  name: string
  category: string
  description: string
  address: string
  timezone: string
  slug: string
  phone: string
  email: string
  active: boolean
  logo_url: string | null
  min_advance_minutes: number
  max_advance_days: number
  cancel_deadline_hours: number
  buffer_minutes: number
}

export interface BusinessDetail extends Business {
  professionals: Professional[]
  services: Service[]
}

export interface Booking {
  id: string
  business_id: string
  professional_id: string
  service_id: string
  starts_at: string
  ends_at: string
  customer_name: string
  customer_email: string | null
  customer_phone: string | null
  status: 'confirmed' | 'cancelled' | 'held' | 'released' | 'completed' | 'no_show'
}

export type NewBooking = Omit<Booking, 'id' | 'ends_at' | 'status'>

export interface DayStats {
  day: string
  bookings: number
  cancellations: number
  revenue_cents: number
  offers: number
  offers_claimed: number
  offers_expired: number
  recovered_revenue_cents: number
  completed: number
  no_shows: number
  booked_minutes: number
  capacity_minutes: number | null
}

export interface TrailEntry {
  seq: number
  type: string
  occurred_at: string
  hash: string
}

export interface Webhook {
  id: string
  url: string
  events: string[]
  created_at: string
}

export interface WebhookDelivery {
  id: string
  event_type: string
  status: 'pending' | 'delivered' | 'failed'
  attempts: number
  last_status_code: number | null
  last_error: string | null
  updated_at: string
}

export interface HourStats {
  weekday: number
  hour: number
  bookings: number
}

export interface WaitlistEntryIn {
  business_id: string
  professional_id: string
  service_id: string
  day: string
  customer_name: string
  customer_email: string
  customer_phone: string
}

export interface Offer {
  id: string
  booking_id: string
  status: 'pending' | 'claimed' | 'expired'
  starts_at: string
  ends_at: string
  expires_at: string
  entry: {
    customer_name: string
    details: {
      business_name: string
      business_address: string
      timezone: string
      professional_name: string
      service_name: string
      price_cents: number
    }
  }
}

export interface ChatMessage {
  role: 'user' | 'assistant' | 'tool'
  content: string
  tool_calls?: { function: { name: string; arguments: Record<string, unknown> } }[]
  tool_name?: string
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message)
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  const body = response.status === 204 ? undefined : await response.json()
  if (!response.ok) {
    const message = typeof body.detail === 'string' ? body.detail : 'Verifique os dados informados'
    throw new ApiError(response.status, message)
  }
  return body
}

export const api = {
  businesses: () => request<Business[]>('/api/catalog/businesses'),
  business: (id: string) => request<BusinessDetail>(`/api/catalog/businesses/${id}`),
  availability: (params: Record<string, string>) =>
    request<{ slots: string[] }>(`/api/booking/availability?${new URLSearchParams(params)}`),
  createBooking: (data: NewBooking) =>
    request<Booking>('/api/booking/bookings', { method: 'POST', body: JSON.stringify(data) }),
  booking: (id: string) => request<Booking>(`/api/booking/bookings/${id}`),
  cancelBooking: (id: string) =>
    request<Booking>(`/api/booking/bookings/${id}/cancel`, { method: 'POST' }),
  joinWaitlist: (data: WaitlistEntryIn) =>
    request<{ id: string; position: number }>('/api/waitlist/entries', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  offer: (id: string) => request<Offer>(`/api/waitlist/offers/${id}`),
  agenda: async (businessId: string, date: string) =>
    request<Booking[]>(`/api/booking/businesses/${businessId}/agenda?date=${date}`, {
      headers: await authorization(),
    }),
  stats: async (businessId: string, from: string, to: string) =>
    request<DayStats[]>(`/api/analytics/businesses/${businessId}/stats?from=${from}&to=${to}`, {
      headers: await authorization(),
    }),
  recordOutcome: async (id: string, outcome: 'completed' | 'no_show') =>
    request<Booking>(`/api/booking/bookings/${id}/outcome`, {
      method: 'POST',
      body: JSON.stringify({ outcome }),
      headers: await authorization(),
    }),
  peakHours: async (businessId: string) =>
    request<HourStats[]>(`/api/analytics/businesses/${businessId}/peak-hours`, {
      headers: await authorization(),
    }),
  trail: async (bookingId: string) =>
    request<TrailEntry[]>(`/api/audit/bookings/${bookingId}/trail`, {
      headers: await authorization(),
    }),
  webhooks: async (businessId: string) =>
    request<Webhook[]>(`/api/webhooks/businesses/${businessId}/webhooks`, {
      headers: await authorization(),
    }),
  createWebhook: async (businessId: string, url: string, events: string[]) =>
    request<Webhook & { secret: string }>(`/api/webhooks/businesses/${businessId}/webhooks`, {
      method: 'POST',
      body: JSON.stringify({ url, events }),
      headers: await authorization(),
    }),
  deleteWebhook: async (businessId: string, id: string) =>
    request<void>(`/api/webhooks/businesses/${businessId}/webhooks/${id}`, {
      method: 'DELETE',
      headers: await authorization(),
    }),
  webhookDeliveries: async (businessId: string, id: string) =>
    request<WebhookDelivery[]>(`/api/webhooks/businesses/${businessId}/webhooks/${id}/deliveries`, {
      headers: await authorization(),
    }),
  claimOffer: (id: string) =>
    request<Offer>(`/api/waitlist/offers/${id}/claim`, { method: 'POST' }),
  chat: (messages: ChatMessage[]) =>
    request<{ messages: ChatMessage[] }>('/api/assistant/chat', {
      method: 'POST',
      body: JSON.stringify({ messages }),
    }),
}

// O assistente só sobe com o perfil `ai`: sem ele o gateway responde 502.
export const assistantOnline = fetch('/api/assistant/openapi.json').then(
  (response) => response.ok,
  () => false,
)

// Assinatura (serviço Billing)

export type PlanId = 'solo' | 'equipe'
export type BillingType = 'PIX' | 'BOLETO' | 'CREDIT_CARD' | 'UNDEFINED'

export interface Plan {
  id: PlanId
  name: string
  price_cents: number
  max_professionals: number
}

export interface Subscription {
  business_id: string
  plan: PlanId
  status: 'trialing' | 'active' | 'past_due' | 'canceled' | 'expired'
  trial_ends_at: string
  next_due_date: string | null
  payment_url: string | null
  plans: Plan[]
}

const subscriptionUrl = (businessId: string) => `/api/billing/businesses/${businessId}/subscription`

export const billingApi = {
  subscription: async (businessId: string) =>
    request<Subscription>(subscriptionUrl(businessId), { headers: await authorization() }),
  checkout: async (businessId: string, plan: PlanId, billing_type: BillingType, cpf_cnpj: string) =>
    request<Subscription>(`${subscriptionUrl(businessId)}/checkout`, {
      method: 'POST',
      body: JSON.stringify({ plan, billing_type, cpf_cnpj }),
      headers: await authorization(),
    }),
  changePlan: async (businessId: string, plan: PlanId) =>
    request<Subscription>(`${subscriptionUrl(businessId)}/plan`, {
      method: 'PUT',
      body: JSON.stringify({ plan }),
      headers: await authorization(),
    }),
  cancel: async (businessId: string) =>
    request<Subscription>(`${subscriptionUrl(businessId)}/cancel`, {
      method: 'POST',
      headers: await authorization(),
    }),
}

// Agenda do dono: encaixe, remarcação, bloqueios e clientes.

export interface ManualBooking {
  professional_id: string
  service_id: string
  starts_at: string
  customer_name: string
  customer_email: string | null
  customer_phone: string | null
}

export interface TimeBlock {
  id: string
  professional_id: string | null
  starts_at: string
  ends_at: string
  reason: string
}

export interface Customer {
  name: string
  email: string | null
  phone: string | null
  bookings: number
  no_shows: number
  last_booking_at: string
}

async function ownerRequest<T>(url: string, method = 'GET', data?: unknown) {
  return request<T>(`/api/booking${url}`, {
    method,
    body: data === undefined ? undefined : JSON.stringify(data),
    headers: await authorization(),
  })
}

export const agendaApi = {
  createBooking: (businessId: string, data: ManualBooking) =>
    ownerRequest<Booking>(`/businesses/${businessId}/bookings`, 'POST', data),
  reschedule: (id: string, starts_at: string, professional_id: string) =>
    ownerRequest<Booking>(`/bookings/${id}/reschedule`, 'POST', { starts_at, professional_id }),
  cancel: (id: string) => ownerRequest<Booking>(`/bookings/${id}/cancel-by-owner`, 'POST'),
  blocks: (businessId: string, date: string) =>
    ownerRequest<TimeBlock[]>(`/businesses/${businessId}/blocks?date=${date}`),
  createBlock: (businessId: string, data: Omit<TimeBlock, 'id'>) =>
    ownerRequest<TimeBlock>(`/businesses/${businessId}/blocks`, 'POST', data),
  deleteBlock: (businessId: string, id: string) =>
    ownerRequest<void>(`/businesses/${businessId}/blocks/${id}`, 'DELETE'),
  customers: (businessId: string) =>
    ownerRequest<Customer[]>(`/businesses/${businessId}/customers`),
  eraseCustomer: (businessId: string, contact: string) =>
    ownerRequest<void>(`/businesses/${businessId}/customers/erase`, 'POST', { contact }),
}

export type BusinessIn = Pick<Business, 'name' | 'category' | 'description' | 'address' | 'phone'>
export type ServiceIn = Omit<Service, 'id'>
export type ProfessionalIn = Omit<Professional, 'id'>

async function send<T>(method: string, url: string, data?: unknown) {
  return request<T>(`/api/catalog${url}`, {
    method,
    body: JSON.stringify(data),
    headers: await authorization(),
  })
}

export const settingsApi = {
  businessBySlug: (slug: string) =>
    request<BusinessDetail>(`/api/catalog/businesses/by-slug/${slug}`),
  myBusiness: () => send<BusinessDetail>('GET', '/me/business'),
  createMyBusiness: (data: BusinessIn) => send<BusinessDetail>('POST', '/me/business', data),
  updateBusiness: (id: string, data: Partial<Business>) =>
    send<Business>('PATCH', `/businesses/${id}`, data),
  createService: (businessId: string, data: ServiceIn) =>
    send<Service>('POST', `/businesses/${businessId}/services`, data),
  updateService: (businessId: string, id: string, data: ServiceIn) =>
    send<Service>('PUT', `/businesses/${businessId}/services/${id}`, data),
  deleteService: (businessId: string, id: string) =>
    send<void>('DELETE', `/businesses/${businessId}/services/${id}`),
  createProfessional: (businessId: string, data: ProfessionalIn) =>
    send<Professional>('POST', `/businesses/${businessId}/professionals`, data),
  updateProfessional: (businessId: string, id: string, data: ProfessionalIn) =>
    send<Professional>('PUT', `/businesses/${businessId}/professionals/${id}`, data),
  deleteProfessional: (businessId: string, id: string) =>
    send<void>('DELETE', `/businesses/${businessId}/professionals/${id}`),
}

export const customerApi = {
  reschedule: (id: string, starts_at: string) =>
    request<Booking>(`/api/booking/bookings/${id}/reschedule-by-customer`, {
      method: 'POST',
      body: JSON.stringify({ starts_at }),
    }),
}

// Logo do estabelecimento e foto dos profissionais (Catalog)

async function putImage<T>(url: string, file: File) {
  return request<T>(`/api/catalog${url}`, {
    method: 'PUT',
    body: file,
    headers: { ...(await authorization()), 'Content-Type': file.type },
  })
}

export const mediaApi = {
  putLogo: (businessId: string, file: File) =>
    putImage<Business>(`/businesses/${businessId}/logo`, file),
  deleteLogo: (businessId: string) => send<void>('DELETE', `/businesses/${businessId}/logo`),
  putPhoto: (businessId: string, id: string, file: File) =>
    putImage<Professional>(`/businesses/${businessId}/professionals/${id}/photo`, file),
  deletePhoto: (businessId: string, id: string) =>
    send<void>('DELETE', `/businesses/${businessId}/professionals/${id}/photo`),
}
