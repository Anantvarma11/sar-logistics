import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from './client'

export const STAGES = ['New', 'Quoted', 'Won', 'Lost'] as const
export type Stage = (typeof STAGES)[number]
export const FOLLOW_UPS = ['overdue', 'today', 'upcoming'] as const
export type FollowUp = (typeof FOLLOW_UPS)[number]

/** What the form sends. The volume stays text, so that no digits are lost on the way. */
export interface EnquiryForm {
  customer: string
  contact: string
  mode: string
  origin: string
  destination: string
  expected_volume: string
  volume_unit: string
  follow_up_date: string
  owner_name: string
}

export interface Enquiry extends EnquiryForm {
  id: string
  stage: Stage
  is_sample: boolean
  created_at: string
  updated_at: string
  /** Null for a won or lost enquiry, which needs no follow-up. */
  follow_up: FollowUp | null
  /** The only moves the server accepts from here. */
  next_stages: Stage[]
}

export interface EnquiryDetail extends Enquiry {
  history: { from_stage: Stage | null; to_stage: Stage; changed_by: string; created_at: string }[]
}

export interface CrmCounts {
  total: number
  samples: number
  follow_ups: Record<FollowUp, number>
  stages: Record<Stage, number>
}

export interface EnquiryList {
  /** The date in India that the follow-ups were worked out with. */
  today: string
  counts: CrmCounts
  enquiries: Enquiry[]
}

export const enquiriesQuery = (filters: { view?: FollowUp; stage?: Stage }) => {
  const search = new URLSearchParams(filters).toString()
  return queryOptions({
    queryKey: ['enquiries', 'list', search],
    queryFn: () => api<EnquiryList>(`/enquiries?${search}`),
  })
}

export const enquiryQuery = (id: string) =>
  queryOptions({
    queryKey: ['enquiries', id],
    queryFn: () => api<EnquiryDetail>(`/enquiries/${encodeURIComponent(id)}`),
  })

/** Any change to an enquiry can move it between lists and change the counts on Home. */
export function useEnquiryRefresh() {
  const queryClient = useQueryClient()
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ['enquiries'] }),
      queryClient.invalidateQueries({ queryKey: ['home'] }),
    ])
}

export function useSaveEnquiry(id?: string) {
  const refresh = useEnquiryRefresh()
  return useMutation({
    mutationFn: (form: EnquiryForm) =>
      api<EnquiryDetail>(id ? `/enquiries/${id}` : '/enquiries', { method: id ? 'PATCH' : 'POST', json: form }),
    onSuccess: refresh,
  })
}

export function useMoveEnquiry(enquiry: Pick<Enquiry, 'id' | 'stage'>) {
  const refresh = useEnquiryRefresh()
  return useMutation({
    mutationFn: (to: Stage) =>
      api<EnquiryDetail>(`/enquiries/${enquiry.id}/stage`, {
        method: 'POST',
        json: { from_stage: enquiry.stage, to_stage: to },
      }),
    onSuccess: refresh,
  })
}

export function useAddSamples() {
  const refresh = useEnquiryRefresh()
  return useMutation({
    mutationFn: () => api<{ added: number }>('/enquiries/samples', { method: 'POST' }),
    onSuccess: refresh,
  })
}
