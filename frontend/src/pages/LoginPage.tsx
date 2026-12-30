import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Eye, EyeOff } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { logIn, meQuery } from '@/api/auth'
import { ApiError } from '@/api/client'
import { Button } from '@/components/ui'
import { safeReturnTo } from '@/lib/returnTo'

function describe(error: Error): string {
  const seconds = error instanceof ApiError ? error.details.retry_after_seconds : undefined
  if (typeof seconds !== 'number') return error.message
  const minutes = Math.ceil(seconds / 60)
  return `Too many failed attempts. Try again in ${minutes} ${minutes === 1 ? 'minute' : 'minutes'}.`
}

const field = 'h-10 w-full rounded-md border border-field bg-card px-3'

export function LoginPage() {
  const [params] = useSearchParams()
  const [showPassword, setShowPassword] = useState(false)
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const login = useMutation({
    mutationFn: logIn,
    onSuccess: (user) => {
      queryClient.setQueryData(meQuery.queryKey, user)
      void navigate(safeReturnTo(params.get('returnTo')), { replace: true })
    },
  })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    login.mutate({ username: String(form.get('username')), password: String(form.get('password')) })
  }

  return (
    <main className="grid min-h-dvh place-items-center p-4">
      <div className="w-full max-w-sm rounded-xl border border-line bg-card p-7">
        <img src="/icon.svg" alt="" className="mb-4 size-10" />
        <h1 className="text-xl font-semibold">SAR Logistics</h1>
        <p className="mt-1 text-muted">Sign in with the credentials provided</p>

        {params.has('ended') && !login.isError && (
          <p role="status" className="mt-4 rounded-md bg-subtle px-3 py-2">
            Your session has ended
          </p>
        )}

        <form onSubmit={submit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="username" className="mb-1 block font-medium">
              Username
            </label>
            <input
              id="username"
              name="username"
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              maxLength={64}
              required
              autoFocus
              className={field}
            />
          </div>
          <div>
            <label htmlFor="password" className="mb-1 block font-medium">
              Password
            </label>
            <div className="relative">
              <input
                id="password"
                name="password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                maxLength={256}
                required
                className={`${field} pr-11`}
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                className="absolute inset-y-0 right-0 grid w-10 place-items-center rounded-md text-muted"
              >
                {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>
          </div>
          {login.isError && (
            <p role="alert" className="font-medium text-bad">
              {describe(login.error)}
            </p>
          )}
          <Button type="submit" variant="primary" className="w-full" disabled={login.isPending}>
            {login.isPending ? 'Signing in…' : 'Sign in'}
          </Button>
        </form>
      </div>
    </main>
  )
}
