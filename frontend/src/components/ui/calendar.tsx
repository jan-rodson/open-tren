import { clsx } from "clsx";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { ComponentProps } from "react";
import { DayPicker } from "react-day-picker";
import { es } from "react-day-picker/locale";
import { BOTON } from "./clases";

const BOTON_MES = clsx(BOTON, "h-7 w-7 border opacity-50 hover:opacity-100");
/** Primer y último día elegidos. La clase va en la celda y el color, en su botón. */
const EXTREMO =
  "bg-accent [&>button]:bg-primary [&>button]:text-primary-foreground [&>button:hover]:bg-primary [&>button:hover]:text-primary-foreground";

export function Calendar(props: ComponentProps<typeof DayPicker>) {
  return (
    <DayPicker
      locale={es}
      showOutsideDays
      className="p-3"
      classNames={{
        months: "relative flex gap-4",
        // En el móvil solo cabe un mes: el último.
        month: "space-y-4 max-[519px]:[&:not(:last-of-type)]:hidden",
        month_caption: "flex h-7 items-center justify-center",
        caption_label: "text-sm font-medium",
        nav: "absolute inset-x-0 top-0 flex justify-between",
        button_previous: BOTON_MES,
        button_next: BOTON_MES,
        month_grid: "w-full border-collapse",
        weekdays: "flex",
        weekday: "w-8 text-[0.8rem] font-normal text-muted-foreground",
        week: "mt-2 flex w-full",
        day: "h-8 w-8 text-center text-sm first:rounded-l-md last:rounded-r-md",
        day_button: clsx(BOTON, "h-8 w-8"),
        range_start: clsx("rounded-l-md", EXTREMO),
        range_middle: "bg-accent text-accent-foreground",
        range_end: clsx("rounded-r-md", EXTREMO),
        today: "rounded-md bg-accent text-accent-foreground",
        outside: "text-muted-foreground",
        hidden: "invisible",
      }}
      components={{
        Chevron: ({ orientation }) =>
          orientation === "left" ? <ChevronLeft className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />,
      }}
      {...props}
    />
  );
}
