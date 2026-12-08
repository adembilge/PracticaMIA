import { LoginForm } from "./LoginForm";
import { RegisterForm } from "./RegisterForm";

/** Which form is shown; each value is also the key of its heading. */
export type AuthMode = "signIn" | "createAccount";

export function AuthForm({ mode, onMode }: { mode: AuthMode; onMode: (mode: AuthMode) => void }) {
  return mode === "signIn" ? (
    <LoginForm onSignUp={() => onMode("createAccount")} />
  ) : (
    <RegisterForm onSignIn={() => onMode("signIn")} />
  );
}
