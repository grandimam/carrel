import * as React from "react"
import { cn } from "@/lib/utils"

function Input({ className, type, ...props }: React.ComponentProps<"input">) {
  return (
    <input
      type={type}
      data-slot="input"
      className={cn(
        "h-[38px] w-full min-w-0 rounded-md border border-input bg-surface px-3 text-[14px] text-ink shadow-e1 transition-[border-color,box-shadow] outline-none placeholder:text-ink-3 disabled:pointer-events-none disabled:opacity-50",
        "focus-visible:border-brand focus-visible:shadow-[0_0_0_3px_rgb(31_69_214/0.2)]",
        "aria-invalid:border-destructive",
        className
      )}
      {...props}
    />
  )
}

export { Input }
