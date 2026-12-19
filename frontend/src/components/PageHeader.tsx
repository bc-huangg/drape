import type { ReactNode } from "react";

interface Props {
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}

export default function PageHeader({ title, children, action }: Props) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="font-editorial text-[2rem] leading-tight sm:text-[2.5rem]">
          {title}
        </h1>
        {children && <div className="mt-2 max-w-3xl text-sm leading-relaxed text-ash [text-wrap:pretty]">{children}</div>}
      </div>
      {action}
    </header>
  );
}
