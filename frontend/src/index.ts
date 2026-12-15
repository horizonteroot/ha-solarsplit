/** SolarSplit card and its editor. */

import { SolarSplitCard } from "./card";
import { SolarSplitCardEditor } from "./editor";

const ELEMENTS: Array<[string, CustomElementConstructor]> = [
  ["solarsplit-card", SolarSplitCard as unknown as CustomElementConstructor],
  ["solarsplit-card-editor", SolarSplitCardEditor as unknown as CustomElementConstructor],
];

for (const [name, element] of ELEMENTS) {
  if (!customElements.get(name)) customElements.define(name, element);
}

interface CardEntry {
  type: string;
  name: string;
  description: string;
  preview: boolean;
  documentationURL: string;
}

const registry = window as unknown as { customCards?: CardEntry[] };
registry.customCards = registry.customCards || [];
// The card picker reads this once, before any card exists: the language of
// the page (Home Assistant sets it from the user profile) is all there is.
const spanish = (document.documentElement.lang || navigator.language || "")
  .toLowerCase()
  .startsWith("es");
const CARD: CardEntry = {
  type: "solarsplit-card",
  name: "SolarSplit",
  description: spanish
    ? "Cómo se aprovecha el excedente: puntuación del día, reparto ahora, cargas y objetivos."
    : "How well the surplus is used: day score, split now, loads and objectives.",
  preview: true,
  documentationURL: "https://github.com/horizonteroot/ha-solarsplit",
};
if (!registry.customCards.some((known) => known.type === CARD.type)) {
  registry.customCards.push(CARD);
}
