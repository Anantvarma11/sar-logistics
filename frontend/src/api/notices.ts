import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from './client'

export interface Notice {
  id: string
  text: string
  link: string
  created_at: string
  read_at: string | null
}

export interface NoticeSwitch {
  kind: string
  label: string
  is_on: boolean
  can_mute: boolean
}

export interface NoticePage {
  unread: number
  total: number
  page: number
  page_size: number
  notices: Notice[]
  switches: NoticeSwitch[]
}

/** Asked again when the page loads or the window gets the focus back, and never on a timer. */
export const unreadQuery = queryOptions({
  queryKey: ['notices', 'unread'],
  queryFn: () => api<{ unread: number }>('/notices/unread'),
  staleTime: 0,
  refetchOnWindowFocus: 'always',
})

export const noticesQuery = (page: number) =>
  queryOptions({
    queryKey: ['notices', page],
    queryFn: () => api<NoticePage>(`/notices?page=${page}`),
    staleTime: 0,
  })

function useNoticeChange<Input>(change: (input: Input) => Promise<void>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: change,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notices'] }),
  })
}

/** One notice, or all of them without an ID. */
export const useMarkRead = () =>
  useNoticeChange((id?: string) => api<void>('/notices/read', { method: 'POST', json: { id } }))

export const useSwitch = () =>
  useNoticeChange(({ kind, is_on }: { kind: string; is_on: boolean }) =>
    api<void>(`/notices/switches/${kind}`, { method: 'PUT', json: { is_on } }),
  )
