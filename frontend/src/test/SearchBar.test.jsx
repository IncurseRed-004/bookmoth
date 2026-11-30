import { useState } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import SearchBar from "../components/SearchBar";
import * as client from "../api/client";

vi.mock("../api/client", async () => {
  const actual = await vi.importActual("../api/client");
  return {
    ...actual,
    fetchSuggestions: vi.fn().mockResolvedValue({
      suggestions: [
        { title: "Pride and Prejudice", author: "Jane Austen", source: "Project Gutenberg" },
      ],
    }),
  };
});

function ControlledSearchBar({ onSubmit }) {
  const [val, setVal] = useState("");
  return <SearchBar value={val} onChange={setVal} onSubmit={onSubmit} />;
}

describe("SearchBar", () => {
  it("renders search input, shows debounced suggestions, and submits query", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render(<ControlledSearchBar onSubmit={onSubmit} />);

    const input = screen.getByRole("combobox");
    await user.type(input, "pride");

    await waitFor(() => {
      expect(client.fetchSuggestions).toHaveBeenCalledWith("pride");
      expect(screen.getByText("Pride and Prejudice")).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /^Search$/i }));
    expect(onSubmit).toHaveBeenCalledWith("pride");
  });
});
