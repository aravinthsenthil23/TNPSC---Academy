import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "@/App";

describe("TNPSC AI Academy Phase 2 Frontend", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/examinations")) {
        return new Response(
          JSON.stringify({
            success: true,
            data: [
              {
                id: "exam-1",
                code: "GROUP_1",
                name_en: "TNPSC Group I",
                name_ta: "TNPSC குரூப் I",
                description_en: "Combined Civil Services - I",
                description_ta: null,
                is_active: true,
                display_order: 1,
              },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      return new Response(
        JSON.stringify({ success: false, error: { code: "UNAUTHORIZED", message: "Auth required" } }),
        { status: 401, headers: { "Content-Type": "application/json" } }
      );
    });
  });

  it("renders landing page and toggles cleanly between English and Tamil", async () => {
    window.history.pushState({}, "", "/");
    render(<App />);

    expect(
      screen.getByText(/Precision Preparation for TNPSC Group I, II, IIA & IV/i)
    ).toBeInTheDocument();

    const langButton = screen.getByRole("button", {
      name: /Switch language to English|மொழியை தமிழுக்கு மாற்றவும்/i,
    });
    fireEvent.click(langButton);

    expect(
      screen.getByText(/TNPSC Group I, II, IIA & IV தேர்வுகளுக்கான துல்லியப் பயிற்சி/i)
    ).toBeInTheDocument();

    fireEvent.click(langButton);
  });

  it("renders student registration form with DB-loaded exam tracks, password strength, and validation", async () => {
    window.history.pushState({}, "", "/register");
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("TNPSC Group I")).toBeInTheDocument();
    });

    const pwInput = screen.getByLabelText(/^Password \*/i);
    fireEvent.change(pwInput, { target: { value: "StrongPass@123" } });
    expect(screen.getByText("Strong")).toBeInTheDocument();

    // Submitting blank form displays field-level validation errors
    fireEvent.click(screen.getByRole("button", { name: /Create Account/i }));
    expect(screen.getByText(/Full name must be at least 2 characters/i)).toBeInTheDocument();
    expect(screen.getByText(/valid 10-digit Indian mobile number/i)).toBeInTheDocument();
    expect(screen.getByText(/must accept the Terms and Conditions/i)).toBeInTheDocument();
  });

  it("renders enterprise login form with mobile/email, remember me, forgot password, and password visibility toggle", () => {
    window.history.pushState({}, "", "/login");
    render(<App />);

    expect(screen.getByLabelText(/Email address or mobile number/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Remember me/i)).toBeInTheDocument();
    expect(screen.getByText(/Forgot password\?/i)).toBeInTheDocument();

    const pwField = screen.getByLabelText(/^Password$/i) as HTMLInputElement;
    expect(pwField.type).toBe("password");
    fireEvent.click(screen.getByRole("button", { name: /Show password/i }));
    expect(pwField.type).toBe("text");
  });
});
