// 0.7.5 (owner): the hero's headline is "Needs attention" and Needs attention's own badge (its count and colour)
// whenever the block counts something; else a calm word ("All good", "Checking after restart"). Read in the page,
// through the cards' shadow roots: the hero's words (without the pulse's hidden word), its badge, and the block's
// title and badge. `same`: the hero says the block's title with the block's badge, the same count and colour.
export async function heroVsBlock(pg) {
  return pg.evaluate(() => {
    const roots = [...document.querySelectorAll("watchfor-panel-card")].map((c) => c.shadowRoot).filter(Boolean);
    const h = roots.map((r) => r.querySelector(".headline")).find(Boolean) ?? null;
    const ph = roots.map((r) => r.querySelector("section.na-panel .na-ph")).find(Boolean) ?? null;
    const hc = h?.querySelector(".count") ?? null;
    const bc = ph?.querySelector(".count") ?? null;
    const words = h
      ? [...h.childNodes]
          .filter((n) => n.nodeType !== 8 && n !== hc && !n.classList?.contains("visually-hidden"))
          .map((n) => n.textContent)
          .join("")
          .replace(/\s+/g, " ")
          .trim()
      : "";
    const title = ph?.querySelector("h2")?.textContent?.trim() ?? "";
    const tone = (el) => /tone-(\w+)/.exec(el?.className ?? "")?.[1] ?? null;
    return {
      words,
      count: hc?.textContent?.trim() ?? null,
      tone: tone(hc),
      title,
      blockCount: bc?.textContent?.trim() ?? null,
      blockTone: tone(bc),
      same: !!hc && !!bc && words === title && hc.textContent.trim() === bc.textContent.trim() && tone(hc) === tone(bc),
      text: `${words}${hc ? ` [${hc.textContent.trim()} ${tone(hc)}]` : ""} | block: ${title}${bc ? ` [${bc.textContent.trim()} ${tone(bc)}]` : ""}`,
    };
  });
}
