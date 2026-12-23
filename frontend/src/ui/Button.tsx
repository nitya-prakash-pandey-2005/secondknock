import type { LucideIcon } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Link } from "wouter";

export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";

interface Look {
  variant?: ButtonVariant;
  size?: "sm" | "md" | "lg";
  icon?: LucideIcon;
  children: ReactNode;
}

const classes = (variant: ButtonVariant, size: string) => `btn btn-${variant} btn-${size}`;

interface ButtonProps extends Look, Omit<ButtonHTMLAttributes<HTMLButtonElement>, "children"> {
  /** Shows a spinner and blocks a second click while the first is being handled. */
  loading?: boolean;
}

export function Button({
  variant = "secondary",
  size = "md",
  icon: Icon,
  loading = false,
  disabled,
  children,
  type = "button",
  ...rest
}: ButtonProps) {
  return (
    <button
      {...rest}
      type={type}
      className={classes(variant, size)}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
    >
      {loading ? <span className="spinner" aria-hidden="true" /> : Icon && <Icon aria-hidden="true" />}
      {children}
    </button>
  );
}

/** A link to another page of the app that looks like a button. */
export function ButtonLink({ to, variant = "secondary", size = "md", icon: Icon, children }: Look & { to: string }) {
  return (
    <Link href={to} className={classes(variant, size)}>
      {Icon && <Icon aria-hidden="true" />}
      {children}
    </Link>
  );
}
