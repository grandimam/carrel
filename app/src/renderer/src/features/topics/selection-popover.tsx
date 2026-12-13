/**
 * Select text on a page to start a thread from it: a small popover with
 * "Start thread ⌘↵" and "Copy" appears under the selection.
 */
import { Copy, MessageSquare } from 'lucide-react'
import { type RefObject, useCallback, useEffect, useState } from 'react'
import { toast } from 'sonner'
import { Kbd } from '@/components/common'
import { Button } from '@/components/ui/button'
import { modKey } from '@/lib/format'

interface Anchor {
  text: string
  top: number
  left: number
}

const MIN_CHARS = 3
const MAX_CHARS = 600

export function SelectionPopover({
  container,
  onStart,
}: {
  container: RefObject<HTMLElement | null>
  onStart: (quote: string) => void
}) {
  const [anchor, setAnchor] = useState<Anchor | null>(null)

  const read = useCallback(() => {
    const root = container.current
    const selection = window.getSelection()
    if (!root || !selection || selection.isCollapsed || selection.rangeCount === 0) return setAnchor(null)
    const range = selection.getRangeAt(0)
    if (!root.contains(range.commonAncestorContainer)) return setAnchor(null)
    const text = selection.toString().replace(/\s+/g, ' ').trim()
    if (text.length < MIN_CHARS) return setAnchor(null)
    const rect = range.getBoundingClientRect()
    const box = root.getBoundingClientRect()
    setAnchor({
      text: text.slice(0, MAX_CHARS),
      top: rect.bottom - box.top + 8,
      left: Math.min(Math.max(rect.left - box.left, 0), Math.max(box.width - 240, 0)),
    })
  }, [container])

  useEffect(() => {
    const root = container.current
    if (!root) return
    const onUp = () => setTimeout(read, 0)
    const onChange = () => {
      const selection = window.getSelection()
      if (!selection || selection.isCollapsed) setAnchor(null)
    }
    root.addEventListener('mouseup', onUp)
    root.addEventListener('keyup', onUp)
    document.addEventListener('selectionchange', onChange)
    return () => {
      root.removeEventListener('mouseup', onUp)
      root.removeEventListener('keyup', onUp)
      document.removeEventListener('selectionchange', onChange)
    }
  }, [container, read])

  useEffect(() => {
    if (!anchor) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Enter' && (event.metaKey || event.ctrlKey)) {
        event.preventDefault()
        onStart(anchor.text)
      } else if (event.key === 'Escape') {
        window.getSelection()?.removeAllRanges()
        setAnchor(null)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [anchor, onStart])

  if (!anchor) return null

  const copy = async () => {
    await navigator.clipboard.writeText(anchor.text)
    toast('Copied')
    setAnchor(null)
  }

  return (
    <div
      role="toolbar"
      aria-label="Selection"
      className="absolute z-10 flex items-center gap-0.5 rounded-lg border border-line-strong bg-surface p-1 shadow-e2"
      style={{ top: anchor.top, left: anchor.left }}
      // Keep the selection while clicking the buttons.
      onMouseDown={(e) => e.preventDefault()}
    >
      <Button variant="ghost" size="sm" onClick={() => onStart(anchor.text)}>
        <MessageSquare strokeWidth={1.75} /> Start thread <Kbd>{modKey}↵</Kbd>
      </Button>
      <span aria-hidden className="h-4 w-px bg-line" />
      <Button variant="ghost" size="sm" onClick={copy}>
        <Copy strokeWidth={1.75} /> Copy
      </Button>
    </div>
  )
}
