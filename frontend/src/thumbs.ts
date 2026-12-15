/** Miniatures of the presets and of every style, for the buttons of the editor. */

import { html, svg, type TemplateResult } from "lit";

const BLUE = "#3D8BFF";
const SUN = "#FFB547";
const OK = "#2DD4BF";
const GRID = "#A78BFA";

function frame(content: TemplateResult): TemplateResult {
  return html`<svg class="thumb" viewBox="0 0 48 30" aria-hidden="true" fill="none">${content}</svg>`;
}

/** By `section.style`, and `preset.name` for the presets. */
export const THUMBS: Record<string, TemplateResult> = {
  "header.full": frame(svg`
    <rect x="4" y="9" width="11" height="11" rx="3.5" fill=${BLUE} opacity="0.35"></rect>
    <rect x="19" y="10" width="14" height="3.5" rx="1.7" fill="currentColor"></rect>
    <rect x="19" y="16" width="10" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
    <rect x="35" y="11.5" width="9" height="6" rx="3" fill=${OK} opacity="0.6"></rect>
  `),
  "header.minimal": frame(svg`
    <rect x="4" y="13" width="18" height="3.5" rx="1.7" fill="currentColor"></rect>
    <circle cx="36" cy="14.8" r="2" fill=${OK}></circle>
    <rect x="40" y="13.5" width="5" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),
  "hero.rings": frame(svg`
    <circle cx="24" cy="15" r="12" stroke=${SUN} stroke-width="2.4" stroke-dasharray="58 80" transform="rotate(-90 24 15)"></circle>
    <circle cx="24" cy="15" r="8.4" stroke=${BLUE} stroke-width="2.4" stroke-dasharray="44 60" transform="rotate(-90 24 15)"></circle>
    <circle cx="24" cy="15" r="4.8" stroke=${OK} stroke-width="2.4" stroke-dasharray="20 40" transform="rotate(-90 24 15)"></circle>
  `),
  "hero.gauge": frame(svg`
    <path d="M12.7 24.3 A13 13 0 1 1 35.3 24.3" stroke="currentColor" opacity="0.25" stroke-width="3" stroke-linecap="round"></path>
    <path d="M12.7 24.3 A13 13 0 0 1 30 6.5" stroke=${BLUE} stroke-width="3" stroke-linecap="round"></path>
    <rect x="20" y="15" width="8" height="4" rx="2" fill="currentColor"></rect>
  `),
  "hero.curve": frame(svg`
    <path d="M4 24 C12 24 14 7 24 7 S36 24 44 24 Z" fill=${BLUE} opacity="0.45"></path>
    <path d="M4 24 C12 24 14 7 24 7 S36 24 44 24" stroke=${SUN} stroke-width="1.6"></path>
    <path d="M4 24h40" stroke="currentColor" opacity="0.3"></path>
  `),
  "hero.number": frame(svg`
    <rect x="13" y="8" width="16" height="11" rx="3" fill="currentColor"></rect>
    <rect x="31" y="13" width="5" height="6" rx="1.5" fill="currentColor" opacity="0.4"></rect>
    <rect x="15" y="22" width="18" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),
  "split_now.bar": frame(svg`
    <rect x="4" y="11" width="19" height="6" rx="3" fill=${BLUE}></rect>
    <rect x="24" y="11" width="12" height="6" rx="3" fill=${BLUE} opacity="0.55"></rect>
    <rect x="37" y="11" width="7" height="6" rx="3" fill=${SUN} opacity="0.7"></rect>
    <rect x="4" y="21" width="12" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
    <rect x="20" y="21" width="12" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),
  "split_now.flow": frame(svg`
    <circle cx="8" cy="15" r="4" fill=${SUN}></circle>
    <path d="M14 15h5" stroke="currentColor" opacity="0.5" stroke-width="1.5"></path>
    <rect x="20" y="11" width="10" height="8" rx="4" fill=${BLUE}></rect>
    <rect x="32" y="11" width="10" height="8" rx="4" fill=${BLUE} opacity="0.55"></rect>
  `),
  "loads.bars": frame(svg`
    <rect x="4" y="6" width="16" height="2.5" rx="1.2" fill="currentColor"></rect>
    <rect x="4" y="10.5" width="40" height="3" rx="1.5" fill="currentColor" opacity="0.2"></rect>
    <rect x="4" y="10.5" width="40" height="3" rx="1.5" fill=${OK}></rect>
    <rect x="4" y="18" width="12" height="2.5" rx="1.2" fill="currentColor"></rect>
    <rect x="4" y="22.5" width="40" height="3" rx="1.5" fill="currentColor" opacity="0.2"></rect>
    <rect x="4" y="22.5" width="22" height="3" rx="1.5" fill=${BLUE}></rect>
  `),
  "loads.priorities": frame(svg`
    <circle cx="7" cy="8" r="2.2" fill=${OK}></circle>
    <rect x="12" y="6.7" width="18" height="2.6" rx="1.3" fill="currentColor"></rect>
    <rect x="36" y="6.7" width="8" height="2.6" rx="1.3" fill="currentColor" opacity="0.4"></rect>
    <circle cx="7" cy="15" r="2.2" fill=${SUN}></circle>
    <rect x="12" y="13.7" width="14" height="2.6" rx="1.3" fill="currentColor"></rect>
    <rect x="36" y="13.7" width="8" height="2.6" rx="1.3" fill="currentColor" opacity="0.4"></rect>
    <circle cx="7" cy="22" r="2.2" stroke="currentColor" opacity="0.6" stroke-width="1.2"></circle>
    <rect x="12" y="20.7" width="16" height="2.6" rx="1.3" fill="currentColor"></rect>
  `),
  "loads.rings": frame(svg`
    <circle cx="10" cy="15" r="5.5" stroke=${OK} stroke-width="2.2"></circle>
    <circle cx="24" cy="15" r="5.5" stroke=${BLUE} stroke-width="2.2" stroke-dasharray="22 40" transform="rotate(-90 24 15)"></circle>
    <circle cx="38" cy="15" r="5.5" stroke=${BLUE} stroke-width="2.2" stroke-dasharray="10 40" transform="rotate(-90 38 15)"></circle>
  `),
  "figures.tiles": frame(svg`
    <rect x="4" y="4" width="19" height="10" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="25" y="4" width="19" height="10" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="4" y="16" width="19" height="10" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="25" y="16" width="19" height="10" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="7" y="8" width="9" height="3" rx="1.5" fill=${OK}></rect>
    <rect x="28" y="8" width="9" height="3" rx="1.5" fill=${SUN}></rect>
    <rect x="7" y="20" width="9" height="3" rx="1.5" fill=${GRID}></rect>
    <rect x="28" y="20" width="9" height="3" rx="1.5" fill="currentColor"></rect>
  `),
  "figures.row": frame(svg`
    <rect x="4" y="9" width="12" height="12" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="18" y="9" width="12" height="12" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="32" y="9" width="12" height="12" rx="2.5" fill="currentColor" opacity="0.22"></rect>
    <rect x="6.5" y="14" width="7" height="3" rx="1.5" fill=${OK}></rect>
    <rect x="20.5" y="14" width="7" height="3" rx="1.5" fill=${SUN}></rect>
    <rect x="34.5" y="14" width="7" height="3" rx="1.5" fill=${GRID}></rect>
  `),
  "figures.inline": frame(svg`
    <rect x="5" y="11" width="9" height="4" rx="2" fill=${OK}></rect>
    <rect x="19.5" y="11" width="9" height="4" rx="2" fill=${SUN}></rect>
    <rect x="34" y="11" width="9" height="4" rx="2" fill=${GRID}></rect>
    <rect x="5" y="18" width="9" height="2" rx="1" fill="currentColor" opacity="0.4"></rect>
    <rect x="19.5" y="18" width="9" height="2" rx="1" fill="currentColor" opacity="0.4"></rect>
    <rect x="34" y="18" width="9" height="2" rx="1" fill="currentColor" opacity="0.4"></rect>
  `),
  "timeline.strip": frame(svg`
    <rect x="4" y="11" width="40" height="8" rx="4" fill="currentColor" opacity="0.18"></rect>
    <rect x="10" y="11" width="12" height="8" fill=${BLUE}></rect>
    <rect x="22" y="11" width="8" height="8" fill=${SUN} opacity="0.7"></rect>
    <rect x="30" y="11" width="5" height="8" fill=${GRID}></rect>
    <path d="M33 8v14" stroke="currentColor" stroke-width="1.4"></path>
  `),
  "timeline.curve": frame(svg`
    <path d="M4 22 C12 22 15 10 24 10 S36 22 44 22 Z" fill=${BLUE} opacity="0.45"></path>
    <path d="M4 22h40" stroke="currentColor" opacity="0.3"></path>
    <path d="M31 7v17" stroke="currentColor" stroke-width="1.4"></path>
  `),
  "footer.sentence": frame(svg`
    <circle cx="8" cy="12" r="3" stroke=${BLUE} stroke-width="1.5"></circle>
    <rect x="14" y="10" width="30" height="2.6" rx="1.3" fill="currentColor" opacity="0.6"></rect>
    <rect x="14" y="16" width="22" height="2.6" rx="1.3" fill="currentColor" opacity="0.6"></rect>
  `),
  "footer.last_decision": frame(svg`
    <circle cx="9" cy="15" r="5" stroke=${BLUE} stroke-width="1.5"></circle>
    <path d="M9 12v3l2 1.3" stroke=${BLUE} stroke-width="1.5" stroke-linecap="round"></path>
    <rect x="18" y="10" width="18" height="3" rx="1.5" fill="currentColor"></rect>
    <rect x="18" y="16.5" width="12" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),
  "preset.rings": frame(svg`
    <circle cx="13" cy="15" r="8" stroke=${SUN} stroke-width="2" stroke-dasharray="38 60" transform="rotate(-90 13 15)"></circle>
    <circle cx="13" cy="15" r="5" stroke=${OK} stroke-width="2" stroke-dasharray="20 40" transform="rotate(-90 13 15)"></circle>
    <rect x="26" y="8" width="18" height="3" rx="1.5" fill=${BLUE}></rect>
    <rect x="26" y="14" width="18" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
    <rect x="26" y="19.5" width="12" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),
  "preset.cockpit": frame(svg`
    <path d="M7 19 A8 8 0 1 1 21 19" stroke=${BLUE} stroke-width="2.4" stroke-linecap="round"></path>
    <rect x="27" y="6" width="8" height="7" rx="2" fill="currentColor" opacity="0.25"></rect>
    <rect x="36.5" y="6" width="8" height="7" rx="2" fill="currentColor" opacity="0.25"></rect>
    <rect x="27" y="15" width="8" height="7" rx="2" fill="currentColor" opacity="0.25"></rect>
    <rect x="36.5" y="15" width="8" height="7" rx="2" fill="currentColor" opacity="0.25"></rect>
    <rect x="4" y="24.5" width="40" height="2.5" rx="1.2" fill=${SUN} opacity="0.6"></rect>
  `),
  "preset.river": frame(svg`
    <path d="M4 20 C12 20 14 6 24 6 S36 20 44 20 Z" fill=${BLUE} opacity="0.45"></path>
    <path d="M4 20 C12 20 14 6 24 6 S36 20 44 20" stroke=${SUN} stroke-width="1.5"></path>
    <rect x="4" y="23.5" width="40" height="2.5" rx="1.2" fill="currentColor" opacity="0.4"></rect>
  `),
  "preset.custom": frame(svg`
    <path d="M6 9h36M6 15h36M6 21h36" stroke="currentColor" opacity="0.35" stroke-width="1.5" stroke-linecap="round"></path>
    <circle cx="16" cy="9" r="2.6" fill=${BLUE}></circle>
    <circle cx="31" cy="15" r="2.6" fill=${SUN}></circle>
    <circle cx="21" cy="21" r="2.6" fill=${OK}></circle>
  `),
};
