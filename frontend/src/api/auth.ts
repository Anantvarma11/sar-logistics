import { queryOptions } from '@tanstack/react-query'
import { api } from './client'

export interface SignedInUser {
  display_name: string
  /** The shared SAR dataset, or null before it is loaded. */
  default_batch_id: string | null
}

export const meQuery = queryOptions({
  queryKey: ['me'],
  queryFn: () => api<SignedInUser>('/auth/me'),
})

export const logIn = (credentials: { username: string; password: string }) =>
  api<SignedInUser>('/auth/login', { method: 'POST', json: credentials })

export const logOut = () => api<void>('/auth/logout', { method: 'POST' })
