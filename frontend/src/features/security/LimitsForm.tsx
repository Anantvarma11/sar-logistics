import { useState, type FormEvent } from 'react'
import { useCan } from '@/api/auth'
import { saveLimits, useSecurityChange, type Limits } from '@/api/security'
import { FormError, SelectField, useUnsaved } from '@/components/form'
import { Button, Card } from '@/components/ui'
import { formatTime } from '@/lib/format'
import { IDLE_CHOICES, limitText, TOTAL_CHOICES } from './limits'

export function LimitsForm({ limits }: { limits: Limits }) {
  const canManage = useCan()('security.manage')
  const unsaved = useUnsaved()
  const [isSaved, setSaved] = useState(false)
  const change = useSecurityChange(saveLimits)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    change.mutate(
      { idle_minutes: Number(form.get('idle_minutes')), total_hours: Number(form.get('total_hours')) },
      {
        onSuccess: () => {
          unsaved.clear()
          setSaved(true)
        },
      },
    )
  }

  function changed() {
    setSaved(false)
    unsaved.mark()
  }

  return (
    <Card className="max-w-3xl space-y-4">
      <p>
        <span className="font-medium">Now:</span> {limitText(limits)}.
      </p>
      {canManage && (
        <form onSubmit={submit} onChange={changed} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <SelectField name="idle_minutes" label="Sign out without use after" defaultValue={limits.idle_minutes}>
              {IDLE_CHOICES.map((minutes) => (
                <option key={minutes} value={minutes}>
                  {minutes} minutes
                </option>
              ))}
            </SelectField>
            <SelectField name="total_hours" label="Sign out in any case after" defaultValue={limits.total_hours}>
              {TOTAL_CHOICES.map((hours) => (
                <option key={hours} value={hours}>
                  {hours} hours
                </option>
              ))}
            </SelectField>
          </div>
          <p className="text-muted">
            This applies to everyone at once, also to people who are signed in now. Anyone already past a new limit has
            to sign in again, and that can include you. 120 minutes and 12 hours are the most the app allows.
          </p>
          <FormError error={change.error} />
          <div className="flex items-center gap-3">
            <Button type="submit" variant="primary" disabled={change.isPending}>
              {change.isPending ? 'Saving…' : 'Save limits'}
            </Button>
            {isSaved && <p role="status">Saved.</p>}
          </div>
        </form>
      )}
      {limits.updated_at && (
        <p className="text-muted">
          Last changed on {formatTime(limits.updated_at)} by {limits.updated_by}.
        </p>
      )}
    </Card>
  )
}
