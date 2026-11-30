const SOURCE_CREDITS = [
  { name: "Project Gutenberg (via Gutendex)", scope: "Public-domain classics (EPUB, MOBI, TXT, HTML)" },
  { name: "Standard Ebooks", scope: "Carefully formatted public-domain ebooks (EPUB, AZW3, KEPUB)" },
  { name: "OpenStax", scope: "Peer-reviewed CC BY / CC BY-NC-SA textbooks (PDF)" },
  { name: "Internet Archive", scope: "Verified public-domain & openly licensed texts/comics (excludes lending-only)" },
  { name: "Open Library", scope: "Metadata, covers, public-scan links, and borrow-only catalog status" },
  { name: "arXiv", scope: "Open-access scientific preprints (PDF)" },
  { name: "PubMed Central", scope: "Open-access biomedical literature (PDF)" },
  { name: "DOAJ & OpenAlex Books", scope: "Open-access academic journals and monographs" },
  { name: "MIT OpenCourseWare & Open Textbook Library", scope: "Open courseware and 1,000+ peer-reviewed open textbooks" },
  { name: "Wikimedia Commons & Wikisource", scope: "Public-domain and CC BY-SA PDFs, books, and historical texts" },
  { name: "Crossref & OpenAlex OA", scope: "Open-access monographs, chapters, and scholarly DOIs" },
  { name: "Comic Book Plus & Digital Comic Museum", scope: "Public-domain Golden Age comics (free account noted where required)" },
  { name: "MANGA Plus, WEBTOON, Tapas, Tappytoon & VIZ (via AniList metadata)", scope: "Official licensed English-translated manga & manhwa read-online links" },
  { name: "Khan Academy, Royal Road, Wattpad, Wuxiaworld, Webnovel", scope: "Outbound read/learn-online links only (no scraping or downloads)" },
];

export default function AboutPage() {
  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-12 space-y-8">
      <section className="space-y-3">
        <h1 className="font-wordmark text-3xl font-bold">About &amp; Legal Notice</h1>
        <p className="text-[var(--bm-muted)] leading-relaxed">
          Bookmoth (&ldquo;Find any free book. Legally.&rdquo;) aggregates exclusively public-domain,
          open-access, Creative Commons, and officially free works. We never index piracy sites,
          shadow libraries, or unauthorized mirrors, and we never bypass registration walls.
        </p>
      </section>

      <section className="rounded-2xl border border-[var(--bm-border)] bg-[var(--bm-surface)] p-6 space-y-3">
        <h2 className="font-semibold text-lg">Source Credits</h2>
        <ul className="space-y-2 text-sm">
          {SOURCE_CREDITS.map((src) => (
            <li key={src.name} className="flex flex-col sm:flex-row sm:justify-between gap-1 border-b border-[var(--bm-border)]/60 pb-2 last:border-none last:pb-0">
              <span className="font-medium">{src.name}</span>
              <span className="text-[var(--bm-muted)]">{src.scope}</span>
            </li>
          ))}
        </ul>
      </section>

      <section className="rounded-2xl border border-[var(--bm-border)] bg-[var(--bm-surface)] p-6 space-y-2">
        <h2 className="font-semibold text-lg">DMCA &amp; Takedown Contact</h2>
        <p className="text-sm text-[var(--bm-muted)]">
          Every record displays its source and license attribution. If you believe any entry
          misstates rights or links to unauthorized material, please contact the site maintainer
          via the configured{" "}
          <code className="px-1.5 py-0.5 rounded bg-[var(--bm-bg)]">CONTACT_EMAIL</code> address
          and the entry will be reviewed and removed promptly.
        </p>
      </section>
    </div>
  );
}
