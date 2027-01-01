import { expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { Status } from "./Status";
it.each([
  [false, false, "Checking services"],
  [true, false, "Services ready"],
  [false, true, "Services unavailable"],
] as const)("displays readiness %s / failure %s", (ready, failed, message) => {
  expect(
    renderToStaticMarkup(<Status ready={ready} failed={failed} />),
  ).toContain(message);
});
