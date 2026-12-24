import * as PopoverPrimitive from "@radix-ui/react-popover";
import { clsx } from "clsx";
import { ComponentProps } from "react";
import { EMERGENTE } from "./clases";

export const Popover = PopoverPrimitive.Root;
export const PopoverTrigger = PopoverPrimitive.Trigger;

export function PopoverContent({ className, ...props }: ComponentProps<typeof PopoverPrimitive.Content>) {
  return (
    <PopoverPrimitive.Portal>
      <PopoverPrimitive.Content align="start" sideOffset={4} className={clsx(EMERGENTE, className)} {...props} />
    </PopoverPrimitive.Portal>
  );
}
