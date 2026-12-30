import { useEffect, type ComponentProps, type ReactNode } from 'react'
import { useBlocker } from 'react-router'
import { ApiError } from '@/api/client'

export const inputLook = 'h-10 w-full rounded-md border border-field bg-card px-3'

/** The server's reason for each field it refused. */
export function fieldProblems(error: Error | null): Partial<Record<string, string>> {
  const fields = error instanceof ApiError ? error.details.fields : undefined
  if (!Array.isArray(fields)) return {}
  return Object.fromEntries(
    fields.map(({ field, reason }: { field: string; reason: string }) => [field, reason.replace(/^Value error, /, '')]),
  )
}

interface FieldProps {
  name: string
  label: string
  problem?: string
  children: ReactNode
}

export function Field({ name, label, problem, children }: FieldProps) {
  return (
    <div>
      <label htmlFor={name} className="mb-1 block font-medium">
        {label}
      </label>
      {children}
      {problem && (
        <p id={`${name}-problem`} className="mt-1 text-xs text-bad">
          {problem}
        </p>
      )}
    </div>
  )
}

type TextFieldProps = ComponentProps<'input'> & { name: string; label: string; problem?: string }

export function TextField({ name, label, problem, ...props }: TextFieldProps) {
  return (
    <Field name={name} label={label} problem={problem}>
      <input
        id={name}
        name={name}
        autoComplete="off"
        aria-describedby={problem && `${name}-problem`}
        className={inputLook}
        {...props}
      />
    </Field>
  )
}

export function FormError({ error }: { error: Error | null }) {
  if (!error) return null
  return (
    <p role="alert" className="font-medium text-bad">
      {error.message}
    </p>
  )
}

export const confirmLeaving = () => window.confirm('Leave without saving? Your changes will be lost.')

/** Asks before a link, the Back button or closing the tab throws away what was typed. */
export function useLeaveWarning(hasChanges: boolean) {
  const blocker = useBlocker(hasChanges)
  useEffect(() => {
    if (blocker.state !== 'blocked') return
    if (confirmLeaving()) blocker.proceed()
    else blocker.reset()
  }, [blocker])
  useEffect(() => {
    if (!hasChanges) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [hasChanges])
}
