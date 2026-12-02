/** Alphabetize the Frappe v16 Apps screen and the default Desktop Icons grid. */
(() => {
  if (typeof frappe === "undefined") return;

  const collator = new Intl.Collator("en", { sensitivity: "base", numeric: true });
  if (frappe.boot?.desktop_page === "Apps") {
    $(document).on("desktop_screen.translationToolsOrder", (_event, { desktop }) => {
      const grid = desktop.wrapper.find(".icons-container > .icons").get(0);
      if (!grid) return;

      const tiles = Array.from(grid.children, (tile) => ({
        tile,
        title: tile.querySelector(".icon-title")?.textContent.trim() ?? "",
      }));
      tiles.sort((left, right) => collator.compare(left.title, right.title));
      grid.append(...tiles.map(({ tile }) => tile));
    });
    return;
  }

  if (!Array.isArray(frappe.boot?.desktop_icons)) {
    return;
  }

  // The Desktop Icons grid compares idx before label. Only update the boot copies.
  const label = (icon) => String(icon.label || icon.name || "").trim();
  frappe.boot.desktop_icons = [...frappe.boot.desktop_icons]
    .sort((left, right) => collator.compare(label(left), label(right)))
    .map((icon, index) => ({ ...icon, idx: index + 1 }));

  console.log("[DeskOrdering] Default icons ordered by English label", {
    count: frappe.boot.desktop_icons.length,
    labels: frappe.boot.desktop_icons.map(label),
  });
})();
