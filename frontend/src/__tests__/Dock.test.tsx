import { fireEvent, render, screen } from "@testing-library/react";
import { BookOpen, LayoutDashboard, Settings } from "lucide-react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import {
  Dock,
  DockPositionControl,
  type DockItemConfig,
  type DockPosition,
} from "@/components/ui/dock";

const SAMPLE_ITEMS: DockItemConfig[] = [
  {
    id: "overview",
    label: "Overview",
    to: "/dashboard",
    end: true,
    icon: <LayoutDashboard className="h-5 w-5" aria-hidden="true" />,
    tileGradientClass: "from-sky-400 to-blue-600",
  },
  {
    id: "materials",
    label: "Study Materials",
    to: "/dashboard/materials",
    icon: <BookOpen className="h-5 w-5" aria-hidden="true" />,
    tileGradientClass: "from-cyan-400 to-blue-600",
  },
  {
    id: "settings",
    label: "Settings",
    to: "/dashboard/settings",
    icon: <Settings className="h-5 w-5" aria-hidden="true" />,
    tileGradientClass: "from-slate-500 to-slate-700",
    badge: "Beta",
  },
];

describe("Dock", () => {
  it("renders all items, marks the active route, and exposes data-dock-position", () => {
    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <Dock items={SAMPLE_ITEMS} position="bottom" ariaLabel="Workspace dock" />
      </MemoryRouter>
    );

    const nav = screen.getByRole("navigation", { name: "Workspace dock" });
    expect(nav).toHaveAttribute("data-dock-position", "bottom");

    const overviewLink = screen.getByRole("link", { name: "Overview" });
    expect(overviewLink).toHaveAttribute("aria-current", "page");

    const materialsLink = screen.getByRole("link", { name: "Study Materials" });
    expect(materialsLink).not.toHaveAttribute("aria-current");
  });

  it("magnifies hovered item and reveals its frosted tooltip with optional badge", () => {
    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <Dock items={SAMPLE_ITEMS} position="bottom" ariaLabel="Workspace dock" />
      </MemoryRouter>
    );

    const settingsLink = screen.getByRole("link", { name: "Settings" });
    const wrapper = settingsLink.parentElement!;
    fireEvent.pointerEnter(wrapper);

    expect(settingsLink.style.transform).toContain("scale(1.480)");
    expect(screen.getByText("Beta")).toBeInTheDocument();

    fireEvent.pointerLeave(wrapper.parentElement!);
    expect(settingsLink.style.transform).toContain("scale(1.000)");
  });

  it("switches dock position via accessible radio group", () => {
    const onChange = vi.fn();
    const positions: DockPosition[] = ["bottom", "top", "left", "right"];

    render(
      <DockPositionControl
        value="bottom"
        onChange={onChange}
        legend="Navigation dock"
        options={positions.map((value) => ({
          value,
          label: value.charAt(0).toUpperCase() + value.slice(1),
          ariaLabel: `Place navigation dock at ${value}`,
        }))}
      />
    );

    expect(screen.getByRole("radiogroup", { name: "Navigation dock" })).toBeInTheDocument();
    const leftRadio = screen.getByRole("radio", { name: "Place navigation dock at left" });
    fireEvent.click(leftRadio);
    expect(onChange).toHaveBeenCalledWith("left");
  });

});
