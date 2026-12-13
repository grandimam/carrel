/** "Reply in this thread": Enter sends, Shift+Enter starts a new line. */
import { FileText, MessageSquare } from 'lucide-react'
import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from 'react'
import { Chip, Kbd, Spinner } from '@/components/common'
import { Button } from '@/components/ui/button'
import { pad } from '@/lib/format'

export function Composer({
  label,
  placeholder,
  topicNumber,
  inThread,
  disabled,
  sending,
  autoFocus,
  onSend,
}: {
  label: string
  placeholder: string
  topicNumber: number
  inThread: boolean
  disabled: boolean
  sending: boolean
  autoFocus?: boolean
  onSend: (text: string) => Promise<unknown> | void
}) {
  const [text, setText] = useState('')
  const field = useRef<HTMLTextAreaElement>(null)

  // Grow with the text, up to a limit.
  useEffect(() => {
    const el = field.current
    if (!el) return
    el.style.height = '0px'
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`
  }, [text])

  const send = async (event?: FormEvent) => {
    event?.preventDefault()
    const value = text.trim()
    if (!value || disabled || sending) return
    try {
      await onSend(value)
      setText('')
    } catch {
      // The caller shows the error; keep the text so it can be sent again.
    }
  }

  const onKey = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      void send()
    }
  }

  return (
    <form
      onSubmit={send}
      className="flex flex-col gap-2 rounded-lg border border-line-strong bg-surface pt-3 pr-3 pb-2.5 pl-3.5 shadow-e1 focus-within:border-brand focus-within:shadow-[0_0_0_3px_rgb(31_69_214/0.2)]"
    >
      <label className="flex flex-col gap-1">
        <span className="text-[12.5px] text-ink-3">{label}</span>
        <textarea
          ref={field}
          rows={1}
          autoFocus={autoFocus}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={onKey}
          placeholder={placeholder}
          className="min-h-8 resize-none bg-transparent py-1.5 text-[14.5px] leading-normal text-ink outline-none placeholder:text-ink-3 focus-visible:shadow-none"
        />
      </label>
      <div className="flex flex-wrap items-center gap-2">
        <Chip>
          <FileText strokeWidth={1.75} aria-hidden /> Page {pad(topicNumber)}
        </Chip>
        {inThread && (
          <Chip>
            <MessageSquare strokeWidth={1.75} aria-hidden /> This thread
          </Chip>
        )}
        <span className="ml-auto">
          <Kbd>↵</Kbd>
        </span>
        <Button type="submit" className="h-8" disabled={disabled || sending || !text.trim()}>
          {sending && <Spinner className="text-white" />} Send
        </Button>
      </div>
    </form>
  )
}
