import { useEffect, useRef } from 'react'
import type { ReactNode } from 'react'

type Props = { title: string; busy: boolean; onClose: () => void; children: ReactNode }

export function Dialog({ title, busy, onClose, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current!
    dialog.showModal()
    return () => dialog.close()
  }, [])

  return <dialog ref={ref} aria-labelledby="dialog-title" onCancel={event => {
    event.preventDefault()
    if (!busy) onClose()
  }}>
    <div className="dialog-heading">
      <h2 id="dialog-title">{title}</h2>
      <button type="button" disabled={busy} onClick={onClose}>Close</button>
    </div>
    {children}
  </dialog>
}
