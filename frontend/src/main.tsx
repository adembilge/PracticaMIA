import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource-variable/bodoni-moda/opsz.css";
import "@fontsource-variable/atkinson-hyperlegible-next/index.css";
import "@fontsource/courier-prime/400.css";
import "@fontsource/courier-prime/700.css";
import { App } from "./App";
import "./styles/index.css";

// `npm run dev:mock` fakes auth and the API. DEV is false in builds, so this is dropped.
const boot =
  import.meta.env.DEV && import.meta.env.VITE_MOCK === "1"
    ? import("./dev/mock").then((mock) => mock.installMock())
    : Promise.resolve();

void boot.then(() => {
  createRoot(document.getElementById("root")!).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
});
