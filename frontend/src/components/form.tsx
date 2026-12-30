import { useEffect, useRef, useState, type ComponentProps, type ReactNode } from 'react'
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

type TextAreaProps = ComponentProps<'textarea'> & { name: string; label: string; problem?: string }

export function TextArea({ name, label, problem, ...props }: TextAreaProps) {
  return (
    <Field name={name} label={label} problem={problem}>
      <textarea
        id={name}
        name={name}
        aria-describedby={problem && `${name}-problem`}
        className="w-full rounded-md border border-field bg-card px-3 py-2"
        {...props}
      />
    </Field>
  )
}

type SelectFieldProps = ComponentProps<'select'> & { name: string; label: string; problem?: string }

/** `id` is only needed when the same page has the field more than once. */
export function SelectField({ name, label, problem, id = name, ...props }: SelectFieldProps) {
  return (
    <Field name={id} label={label} problem={problem}>
      <select
        id={id}
        name={name}
        aria-describedby={problem && `${id}-problem`}
        className={`${inputLook} min-w-0`}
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

export interface Unsaved {
  /** True once something was typed and not saved. */
  has: boolean
  mark: () => void
  clear: () => void
  /** Whether it is fine to close: nothing to lose, or the visitor agreed to lose it. */
  mayLeave: () => boolean
}

/** Asks before a link, the Back button or closing the tab throws away what was typed. */
export function useUnsaved(): Unsaved {
  const [has, setHas] = useState(false)
  // Read at the moment of leaving. State alone would still be old right after a save.
  const now = useRef(false)
  const set = (value: boolean) => {
    now.current = value
    setHas(value)
  }
  const mayLeave = () => {
    if (now.current && !window.confirm('Leave without saving? Your changes will be lost.')) return false
    set(false)
    return true
  }
  useBlocker(() => !mayLeave())
  useEffect(() => {
    if (!has) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [has])
  return { has, mark: () => set(true), clear: () => set(false), mayLeave }
}
