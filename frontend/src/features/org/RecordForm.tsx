import type { FormEvent, ReactNode } from 'react'
import { useOrgChange } from '@/api/org'
import { fieldProblems, FormError, SelectField, TextArea, TextField, type Unsaved } from '@/components/form'
import { Button } from '@/components/ui'

export interface FormField {
  name: string
  label: string
  value: string | null
  required?: boolean
  maxLength?: number
  /** A box for a few lines of text. */
  isLong?: boolean
  /** A list to choose from, where an empty choice means "Not set". */
  options?: { id: string; name: string }[]
}

interface RecordFormProps {
  fields: FormField[]
  /** Values that are sent along but not shown. */
  extra?: Record<string, boolean>
  submitLabel: string
  save: (form: Record<string, string | boolean | null>) => Promise<unknown>
  unsaved: Unsaved
  onDone: () => void
  onCancel: () => void
  children?: ReactNode
}

/** The form behind the profile, business units, teams and projects: a few named boxes. */
export function RecordForm(props: RecordFormProps) {
  const { fields, extra, submitLabel, save, unsaved, onDone, onCancel, children } = props
  const change = useOrgChange(save)
  const problems = fieldProblems(change.error)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>
    change.mutate(
      { ...form, ...extra },
      {
        onSuccess: () => {
          unsaved.clear()
          onDone()
        },
      },
    )
  }

  return (
    <form onSubmit={submit} onChange={unsaved.mark} className="space-y-4">
      {fields.map(({ name, label, value, required, maxLength, isLong, options }) => {
        const shared = {
          name,
          label: required ? label : `${label} (optional)`,
          problem: problems[name],
          defaultValue: value ?? '',
          required,
        }
        if (options) {
          return (
            <SelectField key={name} {...shared}>
              <option value="">Not set</option>
              {options.map((option) => (
                <option key={option.id} value={option.id}>
                  {option.name}
                </option>
              ))}
            </SelectField>
          )
        }
        return isLong ? (
          <TextArea key={name} {...shared} rows={3} maxLength={maxLength} />
        ) : (
          <TextField key={name} {...shared} maxLength={maxLength} />
        )
      })}
      {children}
      <FormError error={change.error} />
      <div className="flex justify-end gap-2">
        <Button onClick={() => unsaved.mayLeave() && onCancel()}>Cancel</Button>
        <Button type="submit" variant="primary" disabled={change.isPending}>
          {change.isPending ? 'Saving…' : submitLabel}
        </Button>
      </div>
    </form>
  )
}
