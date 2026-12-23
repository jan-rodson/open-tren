import * as TabsPrimitive from "@radix-ui/react-tabs";
import { clsx } from "clsx";
import { ComponentProps } from "react";
import { FOCO } from "./clases";

export const Tabs = TabsPrimitive.Root;

export function TabsList(props: ComponentProps<typeof TabsPrimitive.List>) {
  return (
    <TabsPrimitive.List
      className="sticky top-0 z-10 grid h-9 auto-cols-fr grid-flow-col rounded-md bg-muted p-1 text-muted-foreground"
      {...props}
    />
  );
}

export function TabsTrigger(props: ComponentProps<typeof TabsPrimitive.Trigger>) {
  return (
    <TabsPrimitive.Trigger
      className={clsx(
        FOCO,
        "whitespace-nowrap rounded px-3 text-xs font-medium data-[state=active]:bg-background data-[state=active]:text-foreground data-[state=active]:shadow-sm",
      )}
      {...props}
    />
  );
}

export function TabsContent(props: ComponentProps<typeof TabsPrimitive.Content>) {
  return <TabsPrimitive.Content className={clsx(FOCO, "mt-2")} {...props} />;
}
