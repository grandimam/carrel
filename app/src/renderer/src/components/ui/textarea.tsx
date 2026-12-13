import * as React from "react"
import { cn } from "@/lib/utils"

function Textarea({ className, ...props }: React.ComponentProps<"textarea">) {
  return (
    <textarea
      data-slot="textarea"
      className={cn(
        "flex field-sizing-content min-h-16 w-full rounded-md border border-input bg-surface px-3 py-2 text-[14px] text-ink shadow-e1 transition-[border-color,box-shadow] outline-none placeholder:text-ink-3 disabled:opacity-50",
        "focus-visible:border-brand focus-visible:shadow-[0_0_0_3px_rgb(31_69_214/0.2)]",
        "aria-invalid:border-destructive",
        className
      )}
      {...props}
    />
  )
}

export { Textarea }
