/** Carrel's mark (logo B, "Margin"): a page with a note in its margin. */
import { cn } from '@/lib/utils'

export function Logo({ className, label }: { className?: string; label?: string }) {
  return (
    <svg
      viewBox="0 0 64 64"
      className={cn('block shrink-0', className)}
      role={label ? 'img' : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
    >
      <rect x="10" y="11" width="26" height="42" rx="4.5" className="fill-ink" />
      <path d="M41 24v10l-5-5z" className="fill-brand" />
      <rect x="40" y="17" width="15" height="23" rx="4.5" className="fill-brand" />
    </svg>
  )
}
