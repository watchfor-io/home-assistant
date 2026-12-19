// QA batch 9: the card joins a number to its unit with a no-break space ("1 problem", "39 Min.", "just now";
// src/nbsp.ts). The suites check texts' words, written with plain spaces, so the texts they read through Playwright
// (a locator's or a page's textContent, innerText, allTextContents, allInnerTexts, getAttribute) come back with a
// no-break space as a plain space. What a page.evaluate() reads is left as it is: that is where the joints themselves
// are checked (interactions-071-align.mjs, "units"). Every suite imports serve.mjs, which imports this.
import { chromium } from "@playwright/test";

const plain = (v) => (typeof v === "string" ? v.replace(/ /g, " ") : v);
let done = false;

function patch(page) {
  if (done) return;
  done = true;
  const locator = Object.getPrototypeOf(page.locator("html"));
  for (const proto of [locator, Object.getPrototypeOf(page), Object.getPrototypeOf(page.mainFrame())]) {
    for (const name of ["textContent", "innerText", "getAttribute"]) {
      const read = proto[name];
      if (typeof read !== "function") continue;
      proto[name] = async function (...args) {
        return plain(await read.apply(this, args));
      };
    }
  }
  for (const name of ["allTextContents", "allInnerTexts"]) {
    const read = locator[name];
    if (typeof read !== "function") continue;
    locator[name] = async function (...args) {
      return (await read.apply(this, args)).map(plain);
    };
  }
}

// The classes behind a page and a locator are known once a page exists: the first browser opens one to learn them.
const launch = chromium.launch;
chromium.launch = async function (...args) {
  const browser = await launch.apply(this, args);
  if (!done) {
    const context = await browser.newContext();
    patch(await context.newPage());
    await context.close();
  }
  return browser;
};
