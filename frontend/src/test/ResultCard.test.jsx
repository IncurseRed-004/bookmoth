import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import ResultCard from "../components/ResultCard";
import * as client from "../api/client";

describe("ResultCard and download flow", () => {
  const downloadableBook = {
    id: "gutendex:1342",
    title: "Pride and Prejudice",
    authors: ["Jane Austen"],
    year: 1813,
    language: "en",
    type: "book",
    source_name: "Project Gutenberg",
    license_label: "Public Domain",
    formats: [{ type: "epub" }, { type: "mobi" }],
    download_available: true,
    access: "direct",
    is_best_match: true,
    badge: "Best match",
  };

  it("renders badges, format selector, and executes one-click download flow", async () => {
    const user = userEvent.setup();
    const onToast = vi.fn();
    const dlSpy = vi
      .spyOn(client, "downloadBookFile")
      .mockResolvedValue("Pride_and_Prejudice.epub");

    render(<ResultCard item={downloadableBook} preferredFormat="epub" onToast={onToast} />);

    expect(screen.getByText("Pride and Prejudice")).toBeInTheDocument();
    expect(screen.getByText("Public Domain")).toBeInTheDocument();
    expect(screen.getByText("Best match")).toBeInTheDocument();

    const dlBtn = screen.getByRole("button", { name: /Download EPUB/i });
    await user.click(dlBtn);

    await waitFor(() => {
      expect(dlSpy).toHaveBeenCalledWith(
        expect.objectContaining({ itemId: "gutendex:1342", format: "epub" })
      );
      expect(onToast).toHaveBeenCalledWith({
        type: "success",
        message: "Saved Pride_and_Prejudice.epub",
      });
    });
    dlSpy.mockRestore();
  });

  it("shows Free account required and Get it on source when account_required", () => {
    const dcmComic = {
      id: "curated:dcm:golden-age",
      title: "Golden Age Comics",
      authors: ["Golden Age"],
      type: "comic",
      source_name: "Digital Comic Museum",
      license_label: "Public Domain",
      formats: [],
      download_available: false,
      access: "account_required",
      read_url: "https://digitalcomicmuseum.com/",
    };

    render(<ResultCard item={dcmComic} />);
    expect(screen.getByText("Free account required")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Get it on source/i })).toHaveAttribute(
      "href",
      "https://digitalcomicmuseum.com/"
    );
    expect(screen.queryByRole("button", { name: /Download/i })).not.toBeInTheDocument();
  });
});
