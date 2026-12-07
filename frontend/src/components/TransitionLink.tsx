import { Link, useLocation, useNavigate, type LinkProps } from "react-router-dom";
import { pageTurn } from "../lib/motion";

type Props = Omit<LinkProps, "to"> & { to: string };

export function TransitionLink({ to, onClick, ...rest }: Props) {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  return (
    <Link
      {...rest}
      to={to}
      onClick={(event) => {
        onClick?.(event);
        if (event.defaultPrevented || event.button !== 0) return;
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        if (to === pathname) return;
        event.preventDefault();
        pageTurn(() => navigate(to));
      }}
    />
  );
}
