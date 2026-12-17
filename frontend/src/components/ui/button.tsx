// Local shadcn-style button, styled with workspace tokens.
import type { ComponentProps } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { twMerge } from "tailwind-merge";
const styles = cva(
  "inline-flex items-center justify-center gap-2 rounded-lg text-sm font-medium transition-colors disabled:opacity-60",
  {
    variants: {
      variant: {
        default: "bg-violet-600 hover:bg-violet-700 text-white px-4 py-2.5",
        ghost: "hover:bg-[var(--hover)] p-2",
        outline:
          "border border-[var(--line)] bg-[var(--panel)] hover:bg-[var(--hover)] px-4 py-2.5",
      },
    },
  },
);
export function Button({
  variant = "default",
  className,
  ...props
}: ComponentProps<"button"> & VariantProps<typeof styles>) {
  return (
    <button className={twMerge(styles({ variant }), className)} {...props} />
  );
}
