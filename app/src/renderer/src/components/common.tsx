/** Small pieces of the design used across pages. */
import { AlertCircle, Check, LoaderCircle, MessageSquare } from 'lucide-react'
import type React from 'react'
import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'

export function Kbd({ children, onDark = false }: { children: ReactNode; onDark?: boolean }) {
  return (
    <kbd
      className={cn(
        'rounded-sm border px-[5px] py-px font-mono text-[10.5px] font-normal',
        onDark ? 'border-white/30 bg-transparent text-white/85' : 'border-line-strong bg-surface text-ink-3',
      )}
    >
      {children}
    </kbd>
  )
}

/** A thread count pill with the speech-bubble icon. */
export function ThreadCount({ count, className }: { count: number; className?: string }) {
  if (!count) return null
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-full bg-pressed px-[7px] py-px font-mono text-[10.5px] text-ink-2',
        className,
      )}
      aria-label={`${count} threads`}
    >
      <MessageSquare className="size-[11px]" strokeWidth={1.75} aria-hidden />
      {count}
    </span>
  )
}

export function ReadMark({ className }: { className?: string }) {
  return <Check className={cn('size-[15px] shrink-0 text-ok', className)} strokeWidth={1.75} aria-label="Read" />
}

export function Num({ n, className }: { n: number; className?: string }) {
  return <span className={cn('font-mono text-[11px] text-ink-3', className)}>{String(n).padStart(2, '0')}</span>
}

export function Eyebrow({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn('text-[12px] font-semibold text-brand', className)}>{children}</div>
}

export function Meta({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn('text-[12.5px] text-ink-3', className)}>{children}</div>
}

export function SectionLabel({ children, className }: { children: ReactNode; className?: string }) {
  return <h2 className={cn('m-0 text-[12px] font-semibold text-ink-3', className)}>{children}</h2>
}

export function Progress({ value, total, className }: { value: number; total: number; className?: string }) {
  const percent = total ? Math.round((value / total) * 100) : 0
  return (
    <div
      className={cn('h-1 rounded-[2px] bg-pressed', className)}
      role="progressbar"
      aria-valuenow={value}
      aria-valuemin={0}
      aria-valuemax={total}
    >
      <div className="h-1 rounded-[2px] bg-brand transition-[width]" style={{ width: `${percent}%` }} />
    </div>
  )
}

export function Segmented<T extends string>({
  options,
  value,
  onChange,
  label,
  className,
}: {
  options: { value: T; label: string }[]
  value: T
  onChange: (value: T) => void
  label: string
  className?: string
}) {
  return (
    <div className={cn('flex gap-0.5 rounded-lg bg-sunken p-[3px]', className)} role="group" aria-label={label}>
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={option.value === value}
          onClick={() => onChange(option.value)}
          className={cn(
            'h-7 flex-1 rounded-[5px] px-3 text-[12.5px] font-medium whitespace-nowrap text-ink-2 hover:text-ink',
            option.value === value && 'bg-surface font-semibold text-ink shadow-seg',
          )}
        >
          {option.label}
        </button>
      ))}
    </div>
  )
}

export function Spinner({ className }: { className?: string }) {
  return <LoaderCircle className={cn('size-4 animate-spin text-ink-3', className)} strokeWidth={2} aria-hidden />
}

export function Notice({
  tone = 'error',
  children,
  action,
}: {
  tone?: 'error' | 'info'
  children: ReactNode
  action?: ReactNode
}) {
  return (
    <div
      role={tone === 'error' ? 'alert' : 'status'}
      className={cn(
        'flex flex-wrap items-center gap-x-3 gap-y-2 rounded-lg border px-3.5 py-3 text-[13.5px] leading-normal',
        tone === 'error' ? 'border-[#f1c9c4] bg-[#fdf3f2] text-[#7a271a]' : 'border-line bg-ground text-ink-2',
      )}
    >
      {tone === 'error' && <AlertCircle className="size-4 shrink-0" aria-hidden />}
      <div className="min-w-0 flex-1 whitespace-pre-wrap">{children}</div>
      {action}
    </div>
  )
}

export function Page({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn('mx-auto flex w-full max-w-[1160px] flex-col px-10 pt-11 pb-16', className)}>{children}</div>
}

export function Chip({ children, onClick, className }: { children: ReactNode; onClick?: () => void; className?: string }) {
  const style = cn(
    'inline-flex h-6 items-center gap-1.5 rounded-full bg-pressed px-[9px] text-[12px] text-ink-2 [&_svg]:size-[13px]',
    onClick && 'hover:bg-[rgb(23_24_26/0.14)] hover:text-ink',
    className,
  )
  return onClick ? (
    <button type="button" onClick={onClick} className={style}>
      {children}
    </button>
  ) : (
    <span className={style}>{children}</span>
  )
}

export function Pill({ tone, children }: { tone: 'ok' | 'brand' | 'muted'; children: ReactNode }) {
  const tones = { ok: 'bg-ok-soft text-ok', brand: 'bg-brand-soft text-brand', muted: 'bg-pressed text-ink-2' }
  return <span className={cn('inline-flex h-[22px] items-center rounded-full px-[9px] text-[12px] font-medium', tones[tone])}>{children}</span>
}

/** A shimmering placeholder bar, as in the design's loading states. */
export function Bar({ className, style }: { className?: string; style?: React.CSSProperties }) {
  return <span aria-hidden className={cn('skeleton-bar block h-2.5 rounded-[5px]', className)} style={style} />
}
