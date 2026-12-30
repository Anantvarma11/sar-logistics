import { useState } from 'react'
import type { TemporaryPassword } from '@/api/access'
import { Button, Card } from '@/components/ui'

/** The only time this password is ever shown. The server keeps just its hash. */
export function TemporaryPasswordCard({ made, onDone }: { made: TemporaryPassword; onDone: () => void }) {
  const [copied, setCopied] = useState('')
  const copy = () =>
    navigator.clipboard.writeText(made.password).then(
      () => setCopied('Copied.'),
      () => setCopied("Your browser didn't allow copying. Select the password instead."),
    )
  return (
    <Card role="status" className="space-y-3">
      <h3 className="font-semibold">Temporary password for {made.username}</h3>
      <p className="flex flex-wrap items-center gap-3">
        <code
          aria-label="Temporary password"
          className="rounded border border-line bg-subtle px-3 py-2 break-all select-all"
        >
          {made.password}
        </code>
        <Button onClick={() => void copy()}>Copy</Button>
        {copied}
      </p>
      <p>
        <strong>It is shown only once.</strong> Pass it on yourself in a safe way, because the app doesn't send email.
        {made.must_change
          ? ' They must choose their own password when they first sign in.'
          : ' Several people share this account, so it keeps this password.'}
      </p>
      <Button variant="primary" onClick={onDone}>
        Done
      </Button>
    </Card>
  )
}
