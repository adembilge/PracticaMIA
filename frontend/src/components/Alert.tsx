import type { ReactNode } from "react";
import { Icon } from "./Icons";

export function Alert({ children }: { children: ReactNode }) {
  return (
    <div className="alert" role="alert">
      <Icon name="alert" />
      <span>{children}</span>
    </div>
  );
}
