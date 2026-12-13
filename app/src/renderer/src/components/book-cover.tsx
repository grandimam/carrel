/**
 * Book covers: a colour and a line-art motif picked from the book's shelf
 * number, drawn in a 150×200 box and scaled to any size.
 */
import { pad } from '@/lib/format'
import { cn } from '@/lib/utils'

const COLORS = ['#1F45D6', '#D4472B', '#1E6B4A', '#6B2D6E', '#2B3340']

const stroke = { fill: 'none', stroke: 'rgb(255 255 255 / 0.55)', strokeWidth: 1.5, vectorEffect: 'non-scaling-stroke' } as const
const filled = { ...stroke, fill: 'rgb(255 255 255 / 0.4)' } as const

const MOTIFS = [
  // bars
  <>
    <rect x={30} y={62} width={104} height={12} rx={4} {...stroke} />
    <rect x={30} y={82} width={104} height={12} rx={4} {...filled} />
    <rect x={30} y={102} width={104} height={12} rx={4} {...stroke} />
  </>,
  // scattered nodes
  <>
    <circle cx={45} cy={69} r={11} {...stroke} />
    <circle cx={117} cy={87} r={11} {...filled} />
    <circle cx={63} cy={113} r={11} {...stroke} />
  </>,
  // nested boxes
  <>
    <rect x={34} y={56} width={70} height={70} rx={6} {...stroke} />
    <rect x={48} y={70} width={42} height={42} rx={4} {...stroke} />
    <rect x={61} y={83} width={16} height={16} rx={3} {...filled} />
  </>,
  // grid of dots
  <>
    {[34, 58, 82].flatMap((x, i) =>
      [60, 84].map((y, j) => <circle key={`${x}-${y}`} cx={x + 7} cy={y + 7} r={7} {...((i + j) % 2 === 0 ? filled : stroke)} />),
    )}
  </>,
  // stacked discs
  <>
    <ellipse cx={68} cy={66} rx={32} ry={10} {...filled} />
    <ellipse cx={68} cy={88} rx={32} ry={10} {...stroke} />
    <ellipse cx={68} cy={110} rx={32} ry={10} {...stroke} />
  </>,
]

export function coverStyle(number: number): { color: string; motif: number } {
  const i = Math.max(0, number - 1)
  return { color: COLORS[(i + Math.floor(i / COLORS.length) * 2) % COLORS.length], motif: i % MOTIFS.length }
}

type Size = 'mini' | 'xs' | 'md' | 'lg'

const SIZES: Record<Size, string> = {
  mini: 'w-5 shrink-0 rounded-[2px_4px_4px_2px] shadow-[inset_3px_0_0_rgb(0_0_0/0.16),0_1px_2px_rgb(23_24_26/0.25)]',
  xs: 'w-[60px] shrink-0 rounded-[2px_4px_4px_2px] shadow-[inset_4px_0_0_rgb(0_0_0/0.16),0_8px_12px_-8px_rgb(23_24_26/0.5),0_1px_2px_rgb(23_24_26/0.25)]',
  md: 'w-full',
  lg: 'w-[176px] shrink-0',
}

export function BookCover({
  number,
  title,
  size = 'md',
  className,
}: {
  number: number
  title: string
  size?: Size
  className?: string
}) {
  const { color, motif } = coverStyle(number)
  const withText = size === 'md' || size === 'lg'
  return (
    <div
      role="img"
      aria-label={`Cover of ${title}`}
      className={cn(
        'relative flex aspect-[3/4] flex-col justify-between overflow-hidden text-white',
        withText &&
          'rounded-[2px_6px_6px_2px] py-3.5 pr-3 pl-[22px] shadow-[inset_8px_0_0_rgb(0_0_0/0.16),inset_9px_0_0_rgb(255_255_255/0.18),0_16px_22px_-12px_rgb(23_24_26/0.5),0_1px_3px_rgb(23_24_26/0.25)]',
        SIZES[size],
        className,
      )}
      style={{ background: color }}
    >
      {size !== 'mini' && (
        <svg className="pointer-events-none absolute inset-0 size-full" viewBox="0 0 150 200" preserveAspectRatio="xMinYMin meet" aria-hidden>
          {MOTIFS[motif]}
        </svg>
      )}
      {withText && (
        <>
          <i className="relative font-mono text-[10.5px] not-italic text-white/90">{pad(number)}</i>
          <b className="relative font-serif text-[18px] leading-[1.14] font-medium tracking-[-0.01em]">{title}</b>
        </>
      )}
    </div>
  )
}
