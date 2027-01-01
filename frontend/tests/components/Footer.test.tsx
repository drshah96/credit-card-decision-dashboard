import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { Footer } from "@/components/Footer";

describe("Footer", () => {
  it("links to the methodology page", () => {
    render(
      <MemoryRouter>
        <Footer />
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: /how we rank cards/i })).toHaveAttribute(
      "href",
      "/methodology",
    );
  });

  // The footer is the only place on the site that tells a visitor how to reach
  // us at all, and corrections from cardholders are the cheapest source of the
  // per-card accuracy this catalog is built on.
  it("offers a contact address for corrections", () => {
    render(
      <MemoryRouter>
        <Footer />
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: /hello@thewalletaudit\.com/i })).toHaveAttribute(
      "href",
      "mailto:hello@thewalletaudit.com",
    );
  });

  // A hand-kept sitewide date went stale on the live site. Cards carry their own.
  it("points to each card's check date and states none of its own", () => {
    const { container } = render(
      <MemoryRouter>
        <Footer />
      </MemoryRouter>,
    );
    const text = container.textContent ?? "";
    expect(text).toContain("Each card's page shows when it was last checked");
    expect(text).not.toMatch(/\b20\d\d\b/);
  });
});
