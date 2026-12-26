import { fireEvent, render, screen } from "@testing-library/react";
import { BookOpen } from "lucide-react";
import { describe, expect, it, vi } from "vitest";

import { Dock } from "@/components/ui/dock";

describe("paper workflow dock", () => {
  it("runs app actions without requiring route navigation", () => {
    const onSelect = vi.fn();

    render(
      <Dock
        items={[{
          id: "upload",
          label: "Upload paper",
          icon: <BookOpen className="h-5 w-5" aria-hidden="true" />,
          onSelect,
        }]}
        position="bottom"
        ariaLabel="Her Victory navigation"
        activeItemId="upload"
      />
    );

    const upload = screen.getByRole("button", { name: "Upload paper" });
    expect(upload).toHaveAttribute("aria-current", "page");
    fireEvent.click(upload);
    expect(onSelect).toHaveBeenCalledOnce();
  });
});
