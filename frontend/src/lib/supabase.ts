import { createClient } from "@supabase/supabase-js";

const url = import.meta.env.VITE_SUPABASE_URL;
const anon = import.meta.env.VITE_SUPABASE_ANON_KEY;

// read before the client, which takes the sign-in link out of the address bar
const hash = window.location.hash;
export const openedFromRecovery = hash.includes("type=recovery");
export const openedFromDeadLink = hash.includes("error_code=otp_expired");

export const supabase = createClient(url ?? "", anon ?? "");

/** Whether the project has Google turned on, so no button leads to an error page. */
export async function googleEnabled(): Promise<boolean> {
  try {
    const response = await fetch(`${url}/auth/v1/settings`, { headers: { apikey: anon ?? "" } });
    return Boolean((await response.json()).external?.google);
  } catch {
    return false;
  }
}
