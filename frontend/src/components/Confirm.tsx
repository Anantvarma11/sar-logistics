import { useEffect, useRef, type ReactNode } from 'react'
import { FormError } from './form'
import { Button, Card } from './ui'

interface ConfirmProps {
  title: string
  /** What will happen, in plain words. */
  effect: string
  error: Error | null
  isPending: boolean
  onConfirm: () => void
  onCancel: () => void
  /** The exact changes, when there are several. */
  children?: ReactNode
}

/** Asks once more before something that is hard to undo or that ends someone's work. */
export function Confirm({ title, effect, error, isPending, onConfirm, onCancel, children }: ConfirmProps) {
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => heading.current?.focus(), [])
  return (
    <Card role="group" aria-label={title} className="space-y-3 border-warn">
      <h3 ref={heading} tabIndex={-1} className="font-semibold">
        {title}?
      </h3>
      <p>{effect}</p>
      {children}
      <FormError error={error} />
      <div className="flex gap-2">
        <Button variant="primary" disabled={isPending} onClick={onConfirm}>
          {isPending ? 'Working…' : `Yes, ${title.charAt(0).toLowerCase()}${title.slice(1)}`}
        </Button>
        <Button onClick={onCancel}>Cancel</Button>
      </div>
    </Card>
  )
}
