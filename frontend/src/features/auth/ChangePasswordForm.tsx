import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { changePassword, meQuery } from '@/api/auth'
import { Button } from '@/components/ui'

const FIELDS = [
  { name: 'current', label: 'Current password', autoComplete: 'current-password' },
  { name: 'next', label: 'New password', autoComplete: 'new-password' },
  { name: 'repeat', label: 'Repeat the new password', autoComplete: 'new-password' },
]

export function ChangePasswordForm({ onDone }: { onDone?: () => void }) {
  const queryClient = useQueryClient()
  const [problem, setProblem] = useState('')
  const change = useMutation({
    mutationFn: changePassword,
    onSuccess: (user) => {
      queryClient.setQueryData(meQuery.queryKey, user)
      onDone?.()
    },
  })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const [current_password, new_password] = [String(form.get('current')), String(form.get('next'))]
    if (new_password !== form.get('repeat')) return setProblem("The two new passwords don't match.")
    setProblem('')
    change.mutate({ current_password, new_password })
  }

  const error = problem || change.error?.message
  return (
    <form onSubmit={submit} className="max-w-sm space-y-4">
      {FIELDS.map(({ name, label, autoComplete }) => (
        <label key={name} className="block">
          <span className="mb-1 block font-medium">{label}</span>
          <input
            name={name}
            type="password"
            autoComplete={autoComplete}
            minLength={name === 'current' ? undefined : 8}
            maxLength={128}
            required
            className="h-9 w-full rounded-md border border-field bg-card px-2.5"
          />
        </label>
      ))}
      <p className="text-muted">At least 8 characters. Every other session of this account will end.</p>
      {error && (
        <p role="alert" className="font-medium text-bad">
          {error}
        </p>
      )}
      <Button type="submit" variant="primary" disabled={change.isPending}>
        {change.isPending ? 'Saving…' : 'Change password'}
      </Button>
    </form>
  )
}
