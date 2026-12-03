import * as Select from "@radix-ui/react-select"
import { IconCheck, IconChevronDown, IconChevronUp } from "@tabler/icons-react"

export function Dropdown<Value extends string>({ label, value, onValueChange, options, className = "" }: {
  label: string
  value: Value
  onValueChange: (value: Value) => void
  options: ReadonlyArray<{ value: Value; label: string }>
  className?: string
}) {
  return (
    <Select.Root value={value} onValueChange={(selected) => onValueChange(selected as Value)}>
      <Select.Trigger
        aria-label={label}
        className={`inline-flex min-h-9 min-w-36 items-center justify-between gap-3 rounded-lg border border-edge bg-paper px-3 py-1.5 text-left text-[13px] font-medium text-ink shadow-[0_1px_2px_#2821360d] hover:border-accent/35 hover:bg-white data-[state=open]:border-accent/55 data-[state=open]:bg-white [&>span:first-child]:truncate ${className}`}
      >
        <Select.Value />
        <Select.Icon asChild>
          <IconChevronDown size={15} aria-hidden="true" className="shrink-0 text-subtle" />
        </Select.Icon>
      </Select.Trigger>
      <Select.Portal>
        <Select.Content
          position="popper"
          align="end"
          sideOffset={6}
          collisionPadding={10}
          className="z-60 max-h-[min(410px,var(--radix-select-content-available-height))] w-[var(--radix-select-trigger-width)] min-w-42 overflow-hidden rounded-xl border border-edge bg-paper font-sans text-ink shadow-[0_10px_28px_#33264522]"
        >
          <Select.ScrollUpButton className="flex h-6 items-center justify-center text-accent">
            <IconChevronUp size={14} aria-hidden="true" />
          </Select.ScrollUpButton>
          <Select.Viewport className="p-1">
            {options.map(({ value: option, label: text }) => (
              <Select.Item
                key={option}
                value={option}
                className="flex min-h-8 cursor-pointer items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-[13px] text-muted outline-none select-none data-highlighted:bg-accent-soft data-highlighted:text-accent data-[state=checked]:font-semibold data-[state=checked]:text-accent"
              >
                <Select.ItemText>{text}</Select.ItemText>
                <Select.ItemIndicator className="shrink-0"><IconCheck size={14} aria-hidden="true" /></Select.ItemIndicator>
              </Select.Item>
            ))}
          </Select.Viewport>
          <Select.ScrollDownButton className="flex h-6 items-center justify-center text-accent">
            <IconChevronDown size={14} aria-hidden="true" />
          </Select.ScrollDownButton>
        </Select.Content>
      </Select.Portal>
    </Select.Root>
  )
}
