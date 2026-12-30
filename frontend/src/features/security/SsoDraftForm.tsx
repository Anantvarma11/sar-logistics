import { useState, type FormEvent } from 'react'
import { useCan } from '@/api/auth'
import { saveDraft, useSecurityChange, type SsoDraft } from '@/api/security'
import { Facts } from '@/components/Facts'
import { fieldProblems, FormError, SelectField, TextArea, TextField, useUnsaved } from '@/components/form'
import { Button, Card } from '@/components/ui'
import { formatTime } from '@/lib/format'

const PROTOCOLS = { oidc: 'OpenID Connect', saml: 'SAML' }

export function SsoDraftForm({ draft }: { draft: SsoDraft }) {
  const canManage = useCan()('security.manage')
  return (
    <div className="grid gap-4 xl:grid-cols-[3fr_2fr]">
      <Card className="space-y-4">
        <p className="rounded-md border border-warn px-3 py-2 font-medium text-warn">
          Draft. Not connected. Saving this doesn't turn on SSO.
        </p>
        {canManage ? <DraftFields draft={draft} /> : <DraftFacts draft={draft} />}
        {draft.updated_at && (
          <p className="text-muted">
            Last changed on {formatTime(draft.updated_at)} by {draft.updated_by}.
          </p>
        )}
      </Card>
      <Card className="space-y-2 self-start">
        <h2 className="font-semibold">Still needed before SSO can work</h2>
        <ul className="list-disc space-y-1 pl-5">
          <li>An app registration made by SAR's IT team.</li>
          <li>Its secret, stored in the hosting settings and never here.</li>
          <li>Sign-in code in this app, which doesn't exist yet.</li>
          <li>A test with real company accounts.</li>
        </ul>
      </Card>
    </div>
  )
}

function DraftFacts({ draft }: { draft: SsoDraft }) {
  return (
    <Facts
      rows={[
        ['Protocol', draft.protocol ? PROTOCOLS[draft.protocol] : 'Not set'],
        ['Issuer address', draft.issuer ?? 'Not set'],
        ['Client ID', draft.client_id ?? 'Not set'],
        ['Company email domain', draft.email_domain ?? 'Not set'],
        ['Notes', draft.notes ?? 'Not set'],
      ]}
    />
  )
}

function DraftFields({ draft }: { draft: SsoDraft }) {
  const unsaved = useUnsaved()
  const [isSaved, setSaved] = useState(false)
  const change = useSecurityChange(saveDraft)
  const problems = fieldProblems(change.error)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    change.mutate(Object.fromEntries(new FormData(event.currentTarget)), {
      onSuccess: () => {
        unsaved.clear()
        setSaved(true)
      },
    })
  }

  function changed() {
    setSaved(false)
    unsaved.mark()
  }

  return (
    <form onSubmit={submit} onChange={changed} className="space-y-4">
      <SelectField name="protocol" label="Protocol" problem={problems.protocol} defaultValue={draft.protocol ?? ''}>
        <option value="">Not set</option>
        {Object.entries(PROTOCOLS).map(([key, label]) => (
          <option key={key} value={key}>
            {label}
          </option>
        ))}
      </SelectField>
      <TextField
        name="issuer"
        label="Issuer address"
        problem={problems.issuer}
        defaultValue={draft.issuer ?? ''}
        maxLength={300}
      />
      <TextField
        name="client_id"
        label="Client ID"
        problem={problems.client_id}
        defaultValue={draft.client_id ?? ''}
        maxLength={200}
      />
      <TextField
        name="email_domain"
        label="Company email domain"
        problem={problems.email_domain}
        defaultValue={draft.email_domain ?? ''}
        maxLength={200}
      />
      <TextArea
        name="notes"
        label="Notes"
        problem={problems.notes}
        defaultValue={draft.notes ?? ''}
        rows={3}
        maxLength={1000}
      />
      <p className="text-muted">
        Never type a secret here. Everyone who can see access settings can read this. Only the format is checked, and no
        address is contacted.
      </p>
      <FormError error={change.error} />
      <div className="flex items-center gap-3">
        <Button type="submit" variant="primary" disabled={change.isPending}>
          {change.isPending ? 'Saving…' : 'Save draft'}
        </Button>
        {isSaved && <p role="status">Draft saved.</p>}
      </div>
    </form>
  )
}
