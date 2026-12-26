import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "@/App";

describe("TNPSC AI Academy workspace routes", () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      const data = ["/tests", "/results/me", "/exams"].some((path) => url.endsWith(path))
        ? []
        : { eligible_questions: 0 };
      return new Response(JSON.stringify({ success: true, data }), {
        headers: { "Content-Type": "application/json" },
      });
    });
  });

  it.each(["/", "/login", "/register"])(
    "opens the shared dashboard from %s without signing in",
    async (path) => {
      window.history.replaceState({}, "", path);
      render(<App />);

      expect(
        await screen.findByRole(
          "heading",
          { name: "Your preparation, in one place." },
          { timeout: 5000 }
        )
      ).toBeInTheDocument();
      expect(window.location.pathname).toBe("/dashboard");
      expect(screen.queryByLabelText(/password/i)).not.toBeInTheDocument();
      expect(vi.mocked(globalThis.fetch).mock.calls.some(([url]) => String(url).includes("/auth/")))
        .toBe(false);
    }
  );

  it("keeps the mock tests route available without signing in", async () => {
    window.history.replaceState({}, "", "/dashboard/mock-tests");
    render(<App />);

    expect(
      await screen.findByRole("heading", { name: "Practice with purpose." }, { timeout: 5000 })
    ).toBeInTheDocument();
    expect(window.location.pathname).toBe("/dashboard/mock-tests");
  });
});
