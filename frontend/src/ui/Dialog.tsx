import { useLayoutEffect, useRef, ReactNode } from 'react'

export function Dialog({
  title,
  children,
  close,
}: {
  title: string
  children: ReactNode
  close: () => void
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useLayoutEffect(() => {
    const dialog = ref.current!
    const previous = document.activeElement
    dialog.showModal()
    return () => {
      dialog.close()
      if (previous instanceof HTMLElement) previous.focus()
    }
  }, [])
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(event) => {
        event.stopPropagation()
        close()
      }}
    >
      <h2>{title}</h2>
      {children}
      <button onClick={close}>Закрыть</button>
    </dialog>
  )
}
