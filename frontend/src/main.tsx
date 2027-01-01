import { configureStore } from "@reduxjs/toolkit";
import { createRoot } from "react-dom/client";
import { Provider } from "react-redux";
import { api } from "./api";
import { Status } from "./Status";
import "./style.css";
const store = configureStore({
  reducer: { [api.reducerPath]: api.reducer },
  middleware: (defaults) => defaults().concat(api.middleware),
});
function App() {
  const health = api.useHealthQuery();
  return (
    <section className="mx-auto max-w-xl p-8">
      <h1 className="mb-4 text-3xl font-semibold">IMG Desk</h1>
      <Status ready={health.data?.status === "ready"} failed={health.isError} />
      <button className="mt-4 underline" onClick={() => health.refetch()}>
        Check again
      </button>
    </section>
  );
}
createRoot(document.getElementById("root")!).render(
  <Provider store={store}>
    <App />
  </Provider>,
);
