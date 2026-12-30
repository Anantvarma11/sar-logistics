import { X } from 'lucide-react'
import { useEffect, useId, useRef, type ReactNode } from 'react'
import { Button } from './ui'

interface DrawerProps {
  title: ReactNode
  subtitle?: string
  wide?: boolean
  onClose: () => void
  children: ReactNode
}

/** The browser's own dialog keeps the focus inside, closes on Escape and returns the focus. */
export function Drawer({ title, subtitle, wide, onClose, children }: DrawerProps) {
  const dialog = useRef<HTMLDialogElement>(null)
  const id = useId()
  useEffect(() => {
    const element = dialog.current
    if (element && !element.open) element.showModal()
  }, [])
  return (
    <dialog
      ref={dialog}
      aria-labelledby={id}
      onClose={(event) => event.target === event.currentTarget && onClose()}
      onClick={(event) => event.target === event.currentTarget && dialog.current?.close()}
      className={`m-0 ml-auto h-dvh max-h-none w-full overflow-y-auto bg-page text-ink shadow-xl backdrop:bg-black/40 ${wide ? 'max-w-6xl' : 'max-w-xl'}`}
    >
      <div className="min-h-full space-y-4 p-4 lg:p-6">
        <header className="flex items-start justify-between gap-3">
          <div>
            <h2 id={id} className="text-lg font-semibold">
              {title}
            </h2>
            {subtitle && <p className="text-muted">{subtitle}</p>}
          </div>
          <Button aria-label="Close" onClick={() => dialog.current?.close()}>
            <X size={18} aria-hidden />
          </Button>
        </header>
        {children}
      </div>
    </dialog>
  )
}
