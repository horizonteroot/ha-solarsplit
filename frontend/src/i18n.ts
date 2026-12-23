/** Texts of the card and its editor, in English and Spanish. */

import type { HomeAssistant } from "./types";

const EN = {
  loading: "Loading SolarSplit…",
  error: "SolarSplit is not available",
  error_hint: "Check that the integration is set up and loaded.",
  render_error: "SolarSplit could not draw this card",
  nothing: "Every section is hidden. Add one in the editor.",
  title: "Surplus",
  shadow: "Shadow mode",
  header_line: "{budget} free · {assigned} assigned",
  header_assigned: "{assigned} assigned",
  metric_day_score: "Day score",
  metric_solar_use: "Solar use",
  metric_objectives_met: "Objectives met",
  metric_no_grid: "No grid",
  metric_objectives_short: "Objectives",
  metric_solar_use_short: "Solar use",
  no_data_yet: "No data yet",
  period_today: "today",
  period_7d: "7-day mean",
  vs_average: "{arrow} {points} pts vs 7-day mean",
  vs_average_one: "{arrow} 1 pt vs 7-day mean",
  same_as_average: "Same as the 7-day mean",
  today_value: "Today {value}",
  grid_from_now: "{power} from the grid now",
  grid_to_now: "{power} to the grid now",
  timeline_title: "Surplus today",
  now: "Now",
  legend_avoidable: "Avoidable spill",
  legend_exported: "Exported",
  legend_grid: "Grid",
  legend_limited: "Export limited",
  legend_curtailed: "Curtailed (estimated)",
  tip_curtailed: "Curtailed (est.)",
  tip_production: "Production",
  tip_from_grid: "From the grid",
  tip_to_grid: "To the grid",
  tip_none: "No data",
  chart_label: "Surplus of the day, every 15 minutes. Use the left and right arrow keys to read each time.",
  flow_sun: "Surplus",
  split_title: "Surplus now",
  split_free: "Free",
  split_none: "No surplus to share now",
  loads_title: "Loads",
  priority: "Priority {priority}",
  objective_hours: "{done} / {minimum} h",
  objective_urgency: "No urgency {value}",
  objective_request: "Request met {value}",
  objective_none_request: "No request",
  objective_met: "Met",
  objective_final: "final",
  objective_blocked: "blocked",
  solar_today: "{energy} kWh solar today",
  dot_running: "Running",
  dot_waiting: "Waiting",
  dot_blocked: "Blocked",
  dot_idle: "No request",
  dot_starting: "Starting",
  dot_off: "Off",
  figures_title: "Figures",
  figure_savings: "Savings",
  figure_avoidable_spill: "Avoidable spill",
  figure_grid_with_sun: "Grid with sun",
  figure_budget: "Budget now",
  figure_solar_used: "Solar used",
  figure_production: "Production",
  figure_curtailed: "Curtailed",
  detail_estimated: "estimated, today",
  detail_estimated_7d: "estimated, 7-day mean",
  export_chip: "Export limited · {reason}",
  export_reason_price: "Sell price",
  export_reason_manual: "Manual",
  export_reason_follow: "By the inverter",
  export_reason_releasing: "Being released",
  footer_export_limited: "Export limited ({reason}).",
  footer_export_limited_plain: "Export limited.",
  footer_curtailment: "The inverter holds back about {power}.",
  footer_measuring: "Export released for a moment to measure the real surplus.",
  detail_of_exported: "of {energy} kWh exported",
  detail_managed_loads: "taken by managed loads",
  detail_assigned: "{power} assigned",
  detail_of_produced: "of {energy} kWh produced",
  detail_now: "now",
  footer_paused: "Paused: the master switch is off and every load stays as it is.",
  footer_zero_injection: "Nothing is switched until the export is allowed again.",
  footer_no_solar: "No solar production: nothing to share until the sun is back.",
  footer_no_solar_fill: "No solar production. {load} runs from the grid to meet its minimum hours.",
  footer_unknown: "Waiting for the first data from SolarSplit.",
  footer_starting: "SolarSplit has just started: nothing is decided until its entities have a state.",
  footer_sharing: "Sharing {power} of surplus: {loads}.",
  footer_free: "{power} of surplus is free.",
  footer_no_surplus: "No surplus right now: the house uses everything the sun gives.",
  footer_waits: "{load} waits: {reason}.",
  footer_blocked: "{load} is blocked: {reason}.",
  footer_all_met: "Every objective of today is met.",
  footer_shadow: "Shadow mode: nothing is switched for real.",
  footer_last: "Last change {ago}: {load} ({action}).",
  load_power: "{load} {power}",
  last_decision: "Last decision",
  last_none: "No switch yet",
  last_line: "{action} · {load}",
  simulated: "simulated",
  ago_now: "just now",
  ago_minutes: "{minutes} min ago",
  ago_hours: "{hours} h ago",
  ago_days: "{days} d ago",
  ed_entry: "Integration",
  ed_only_entry: "(the only one)",
  ed_title: "Title",
  ed_preset: "Preset",
  ed_preset_rings: "Rings",
  ed_preset_cockpit: "Cockpit",
  ed_preset_river: "River",
  ed_preset_custom: "Custom",
  ed_sections: "Sections",
  ed_sections_hint: "Drag to reorder, or use the arrow keys on the handle.",
  ed_hidden: "Hidden sections",
  ed_add: "Add {name}",
  ed_move: "Move {name}",
  ed_hide: "Hide {name}",
  ed_expand: "Options of {name}",
  ed_collapse: "Close the options of {name}",
  ed_style: "Style",
  ed_metric: "Figure in the centre",
  ed_loads: "Loads",
  ed_loads_all: "All with something to show",
  ed_loads_none: "No loads found",
  ed_figures: "Figures",
  ed_count: "{count} of {total}",
  ed_appearance: "Appearance",
  ed_theme: "Theme",
  ed_theme_glass: "Glass (dark)",
  ed_theme_auto: "Home Assistant theme",
  ed_period: "Figures of",
  ed_period_today: "Today",
  ed_period_7d: "7-day mean",
  ed_language: "Language",
  ed_language_auto: "Automatic",
  ed_language_en: "English",
  ed_language_es: "Spanish",
  ed_animations: "Animations",
  ed_on: "On",
  ed_off: "Off",
  ed_warnings: "Ignored in the YAML",
  warn_unknown_key: "Unknown option: {where}",
  warn_unknown_section: "Unknown section: {where}",
  warn_duplicate_section: "Section listed twice: {where}",
  warn_unknown_style: "Unknown style: {where}",
  warn_unknown_value: "Unknown value: {where}",
  warn_curve_twice: "The curve is already the hero: the timeline uses the strip",
  section_header: "Header",
  section_hero: "Hero",
  section_split_now: "Surplus now",
  section_loads: "Loads",
  section_figures: "Figures",
  section_timeline: "Timeline",
  section_footer: "Footer",
  style_full: "Full",
  style_minimal: "Minimal",
  style_rings: "Rings",
  style_gauge: "Gauge",
  style_curve: "Curve",
  style_number: "Number",
  style_bar: "Bar",
  style_flow: "Flow",
  style_bars: "Bars",
  style_priorities: "Priorities",
  style_tiles: "Tiles",
  style_row: "Row",
  style_inline: "Inline",
  style_strip: "Strip",
  style_sentence: "Sentence",
  style_last_decision: "Last decision",
  card_description: "How well the surplus is used: day score, split now, loads and objectives.",
  // Names of the states, as the integration translates them
  // (translations/en.json): the card uses them when it speaks a language
  // other than the one of the user profile.
  reason_paused: "Paused",
  reason_settling: "Waiting for the last change to settle",
  reason_steady: "No change needed",
  reason_fits: "Fits in the surplus",
  reason_no_budget: "Not enough surplus",
  reason_waiting_higher: "Waiting for higher priority loads",
  reason_not_eligible: "Usage condition not met",
  reason_min_on_time: "Minimum on time",
  reason_min_off_time: "Minimum off time",
  reason_on_delay: "Switch-on delay",
  reason_off_delay: "Switch-off delay",
  reason_manual: "Changed manually",
  reason_unmanaged: "Not managed",
  reason_unavailable: "Unavailable",
  reason_global_condition: "Global condition off",
  reason_variable: "Regulated externally",
  reason_global_shutdown: "Global condition off: switching off",
  reason_grid_unknown: "Grid reading missing or frozen",
  reason_mode_unknown: "Export-limited entity unknown",
  reason_global_unknown: "Global condition unknown",
  reason_condition_unknown: "Usage condition unknown",
  reason_switched_off: "Switched off externally",
  reason_external: "Regulated by the device outside its automatic mode",
  reason_full_power: "Full power: nothing ahead of it",
  reason_limited: "Limited to what the self-regulating loads ahead leave",
  reason_target_reached: "Daily target reached",
  reason_waiting_request: "Waiting for a request",
  reason_out_of_season: "Out of season",
  reason_season_unknown: "Season unknown",
  reason_grid_fill: "Filling the minimum from the grid (cheapest hours)",
  reason_grid_fill_no_price: "Filling the minimum from the grid (no prices: last hours)",
  reason_grid_fill_urgent: "Urgent minimum from the grid",
  reason_safety_stop: "Stopped for safety",
  reason_run_request: "Asked to run now",
  reason_request_end: "Its request has ended",
  reason_opt_out: "The water heater's manager wants no sun for now",
  reason_hold: "Held on by request",
  reason_grid_limit: "Grid fill would exceed the contracted power",
  reason_no_solar: "No solar production: left as it is",
  reason_maintenance: "Maintenance: nothing is switched",
  reason_source_change: "Grid sensor changed: waiting for the smoothing window",
  reason_grid_feed: "Follows the real grid: nothing reserved ahead of it",
  reason_grid_feed_reserved: "Follows the virtual grid: surplus reserved for the loads ahead",
  reason_starting: "Starting: waiting for its input entities to have a state",
  state_on: "On",
  state_off: "Off",
  state_waiting: "Waiting",
  state_blocked: "Blocked",
  state_manual: "Manual",
  state_unmanaged: "Not managed",
  state_unavailable: "Unavailable",
  state_external: "External",
  state_starting: "Starting",
  mode_normal: "Normal",
  mode_zero_injection: "Export limited",
  mode_paused: "Paused",
  mode_no_solar: "No solar production",
  mode_starting: "Starting",
  action_none: "None",
  action_turn_on: "Switch on",
  action_turn_off: "Switch off",
};

type Key = keyof typeof EN;

const ES: Record<Key, string> = {
  loading: "Cargando SolarSplit…",
  error: "SolarSplit no está disponible",
  error_hint: "Comprueba que la integración está configurada y cargada.",
  render_error: "SolarSplit no ha podido dibujar esta tarjeta",
  nothing: "Todas las secciones están ocultas. Añade alguna en el editor.",
  title: "Excedentes",
  shadow: "Modo sombra",
  header_line: "{budget} libres · {assigned} asignados",
  header_assigned: "{assigned} asignados",
  metric_day_score: "Puntuación del día",
  metric_solar_use: "Aprovechamiento solar",
  metric_objectives_met: "Objetivos cumplidos",
  metric_no_grid: "Sin red",
  metric_objectives_short: "Objetivos",
  metric_solar_use_short: "Uso solar",
  no_data_yet: "Sin datos todavía",
  period_today: "hoy",
  period_7d: "media de 7 días",
  vs_average: "{arrow} {points} puntos frente a la media de 7 días",
  vs_average_one: "{arrow} 1 punto frente a la media de 7 días",
  same_as_average: "Igual que la media de 7 días",
  today_value: "Hoy {value}",
  grid_from_now: "{power} de la red ahora",
  grid_to_now: "{power} a la red ahora",
  timeline_title: "Excedente de hoy",
  now: "Ahora",
  legend_avoidable: "Vertido evitable",
  legend_exported: "Vertido",
  legend_grid: "Red",
  legend_limited: "Exportación limitada",
  legend_curtailed: "Recortado (estimado)",
  tip_curtailed: "Recortado (est.)",
  tip_production: "Producción",
  tip_from_grid: "De la red",
  tip_to_grid: "A la red",
  tip_none: "Sin datos",
  chart_label: "Excedente del día, cada 15 minutos. Usa las flechas izquierda y derecha para leer cada hora.",
  flow_sun: "Excedente",
  split_title: "Excedente ahora",
  split_free: "Libre",
  split_none: "Ahora no hay excedente que repartir",
  loads_title: "Cargas",
  priority: "Prioridad {priority}",
  objective_hours: "{done} / {minimum} h",
  objective_urgency: "Sin urgencia {value}",
  objective_request: "Petición atendida {value}",
  objective_none_request: "Sin petición",
  objective_met: "Cumplido",
  objective_final: "final",
  objective_blocked: "bloqueada",
  solar_today: "{energy} kWh solares hoy",
  dot_running: "En marcha",
  dot_waiting: "Esperando",
  dot_blocked: "Bloqueada",
  dot_idle: "Sin petición",
  dot_starting: "Arrancando",
  dot_off: "Apagada",
  figures_title: "Cifras",
  figure_savings: "Ahorro",
  figure_avoidable_spill: "Vertido evitable",
  figure_grid_with_sun: "Red con sol",
  figure_budget: "Presupuesto ahora",
  figure_solar_used: "Solar aprovechada",
  figure_production: "Producción",
  figure_curtailed: "Recortado",
  detail_estimated: "estimado, hoy",
  detail_estimated_7d: "estimado, media de 7 días",
  export_chip: "Exportación limitada · {reason}",
  export_reason_price: "Precio de venta",
  export_reason_manual: "Manual",
  export_reason_follow: "Por el inversor",
  export_reason_releasing: "Liberándose",
  footer_export_limited: "Exportación limitada ({reason}).",
  footer_export_limited_plain: "Exportación limitada.",
  footer_curtailment: "El inversor recorta unos {power}.",
  footer_measuring: "Exportación liberada un momento para medir el excedente real.",
  detail_of_exported: "de {energy} kWh vertidos",
  detail_managed_loads: "de las cargas gestionadas",
  detail_assigned: "{power} asignados",
  detail_of_produced: "de {energy} kWh producidos",
  detail_now: "ahora",
  footer_paused: "En pausa: el interruptor general está apagado y cada carga se queda como está.",
  footer_zero_injection: "No se cambia nada hasta que se pueda verter de nuevo.",
  footer_no_solar: "Sin producción solar: no hay nada que repartir hasta que vuelva el sol.",
  footer_no_solar_fill: "Sin producción solar. {load} funciona con red para completar sus horas mínimas.",
  footer_unknown: "Esperando los primeros datos de SolarSplit.",
  footer_starting: "SolarSplit acaba de arrancar: no se decide nada hasta que sus entidades tengan estado.",
  footer_sharing: "Repartiendo {power} de excedente: {loads}.",
  footer_free: "Hay {power} de excedente libre.",
  footer_no_surplus: "Ahora no hay excedente: la casa consume todo lo que da el sol.",
  footer_waits: "{load} espera: {reason}.",
  footer_blocked: "{load} está bloqueada: {reason}.",
  footer_all_met: "Todos los objetivos de hoy están cumplidos.",
  footer_shadow: "Modo sombra: no se enciende ni se apaga nada de verdad.",
  footer_last: "Último cambio {ago}: {load} ({action}).",
  load_power: "{load} {power}",
  last_decision: "Última decisión",
  last_none: "Todavía ningún cambio",
  last_line: "{action} · {load}",
  simulated: "simulada",
  ago_now: "ahora mismo",
  ago_minutes: "hace {minutes} min",
  ago_hours: "hace {hours} h",
  ago_days: "hace {days} d",
  ed_entry: "Integración",
  ed_only_entry: "(la única)",
  ed_title: "Título",
  ed_preset: "Preset",
  ed_preset_rings: "Anillos",
  ed_preset_cockpit: "Cabina",
  ed_preset_river: "Río",
  ed_preset_custom: "Personalizado",
  ed_sections: "Secciones",
  ed_sections_hint: "Arrastra para ordenar, o usa las flechas del teclado sobre el asa.",
  ed_hidden: "Secciones ocultas",
  ed_add: "Añadir {name}",
  ed_move: "Mover {name}",
  ed_hide: "Ocultar {name}",
  ed_expand: "Opciones de {name}",
  ed_collapse: "Cerrar las opciones de {name}",
  ed_style: "Estilo",
  ed_metric: "Cifra central",
  ed_loads: "Cargas",
  ed_loads_all: "Todas las que tengan algo que mostrar",
  ed_loads_none: "No se han encontrado cargas",
  ed_figures: "Cifras",
  ed_count: "{count} de {total}",
  ed_appearance: "Apariencia",
  ed_theme: "Tema",
  ed_theme_glass: "Cristal (oscuro)",
  ed_theme_auto: "Tema de Home Assistant",
  ed_period: "Cifras de",
  ed_period_today: "Hoy",
  ed_period_7d: "Media de 7 días",
  ed_language: "Idioma",
  ed_language_auto: "Automático",
  ed_language_en: "Inglés",
  ed_language_es: "Español",
  ed_animations: "Animaciones",
  ed_on: "Sí",
  ed_off: "No",
  ed_warnings: "Ignorado en el YAML",
  warn_unknown_key: "Opción desconocida: {where}",
  warn_unknown_section: "Sección desconocida: {where}",
  warn_duplicate_section: "Sección repetida: {where}",
  warn_unknown_style: "Estilo desconocido: {where}",
  warn_unknown_value: "Valor desconocido: {where}",
  warn_curve_twice: "La curva ya es el hero: la línea de tiempo usa la franja",
  section_header: "Cabecera",
  section_hero: "Hero",
  section_split_now: "Excedente ahora",
  section_loads: "Cargas",
  section_figures: "Cifras",
  section_timeline: "Línea de tiempo",
  section_footer: "Pie",
  style_full: "Completa",
  style_minimal: "Mínima",
  style_rings: "Anillos",
  style_gauge: "Medidor",
  style_curve: "Curva",
  style_number: "Número",
  style_bar: "Barra",
  style_flow: "Flujo",
  style_bars: "Barras",
  style_priorities: "Prioridades",
  style_tiles: "Baldosas",
  style_row: "Fila",
  style_inline: "En línea",
  style_strip: "Franja",
  style_sentence: "Frase",
  style_last_decision: "Última decisión",
  card_description: "Cómo se aprovecha el excedente: puntuación del día, reparto ahora, cargas y objetivos.",
  reason_paused: "En pausa",
  reason_settling: "Esperando a que se asiente el último cambio",
  reason_steady: "Sin cambios",
  reason_fits: "Cabe en el excedente",
  reason_no_budget: "Excedente insuficiente",
  reason_waiting_higher: "Esperando a cargas de más prioridad",
  reason_not_eligible: "Condición de uso no cumplida",
  reason_min_on_time: "Tiempo mínimo encendida",
  reason_min_off_time: "Tiempo mínimo apagada",
  reason_on_delay: "Retardo de encendido",
  reason_off_delay: "Retardo de apagado",
  reason_manual: "Cambiada a mano",
  reason_unmanaged: "No gestionada",
  reason_unavailable: "No disponible",
  reason_global_condition: "Condición global apagada",
  reason_variable: "Regulada externamente",
  reason_global_shutdown: "Condición global apagada: se apaga",
  reason_grid_unknown: "Lectura de red ausente o congelada",
  reason_mode_unknown: "Entidad de exportación limitada desconocida",
  reason_global_unknown: "Condición global desconocida",
  reason_condition_unknown: "Condición de uso desconocida",
  reason_switched_off: "Apagada desde fuera",
  reason_external: "Regulada por el dispositivo fuera de su modo automático",
  reason_full_power: "Potencia máxima: nada por delante",
  reason_limited: "Limitada a lo que dejan las cargas anteriores que se regulan solas",
  reason_target_reached: "Objetivo diario cumplido",
  reason_waiting_request: "Esperando una petición",
  reason_out_of_season: "Fuera de temporada",
  reason_season_unknown: "Temporada desconocida",
  reason_grid_fill: "Completando el mínimo con red (horas más baratas)",
  reason_grid_fill_no_price: "Completando el mínimo con red (sin precios: últimas horas)",
  reason_grid_fill_urgent: "Mínimo urgente con red",
  reason_safety_stop: "Parada por seguridad",
  reason_run_request: "Marcha pedida",
  reason_request_end: "Su petición ha terminado",
  reason_opt_out: "Quien gestiona el termo no quiere sol por ahora",
  reason_hold: "Retenida encendida por petición",
  reason_grid_limit: "El llenado con red superaría la potencia contratada",
  reason_no_solar: "Sin producción solar: se deja como está",
  reason_maintenance: "Mantenimiento: no se enciende ni se apaga nada",
  reason_source_change: "Cambio de sensor de red: esperando la ventana de suavizado",
  reason_grid_feed: "Sigue la red real: nada reservado por delante",
  reason_grid_feed_reserved: "Sigue la red virtual: excedente reservado para las cargas de delante",
  reason_starting: "Arrancando: esperando a que sus entidades de entrada tengan estado",
  state_on: "Encendida",
  state_off: "Apagada",
  state_waiting: "Esperando",
  state_blocked: "Bloqueada",
  state_manual: "Manual",
  state_unmanaged: "No gestionada",
  state_unavailable: "No disponible",
  state_external: "Externa",
  state_starting: "Arrancando",
  mode_normal: "Normal",
  mode_zero_injection: "Exportación limitada",
  mode_paused: "En pausa",
  mode_no_solar: "Sin sol",
  mode_starting: "Arrancando",
  action_none: "Ninguna",
  action_turn_on: "Encender",
  action_turn_off: "Apagar",
};

function supported(language: string | undefined | null): language is string {
  const code = (language || "").toLowerCase();
  return code.startsWith("es") || code.startsWith("en");
}

export function isSpanish(language: string): boolean {
  return language.toLowerCase().startsWith("es");
}

/** Language the user picked in their Home Assistant profile. */
export function profileLanguage(hass?: HomeAssistant): string | undefined {
  return (hass && ((hass.locale && hass.locale.language) || hass.language)) || undefined;
}

/**
 * Language of the card. With `es` or `en` in its options, that one. Otherwise
 * the language of the user profile; if it is missing or the card is not
 * translated into it, the language of the server; and failing that, English.
 */
export function resolveLanguage(hass: HomeAssistant | undefined, option?: string): string {
  if (option === "es" || option === "en") return option;
  const profile = profileLanguage(hass);
  if (supported(profile)) return profile;
  const server = hass && hass.config ? hass.config.language : undefined;
  if (supported(server)) return server;
  return "en";
}

/** Text of a key in a language. */
export function t(
  language: string,
  key: Key,
  values: Record<string, string | number> = {},
): string {
  let text = (isSpanish(language) ? ES : EN)[key] || EN[key] || key;
  for (const name of Object.keys(values)) {
    text = text.split(`{${name}}`).join(String(values[name]));
  }
  return text;
}

/** Whether a key exists (state names are looked up by a built key). */
export function known(key: string): key is Key {
  return Object.prototype.hasOwnProperty.call(EN, key);
}

/** Name of a state code (`reason`, `state`, `mode` or `action`), or the code itself. */
export function label(language: string, kind: string, code: string | null | undefined): string {
  if (!code) return "—";
  const key = `${kind}_${code}`;
  return known(key) ? t(language, key) : code;
}

/** A number with the decimal and thousands separators of the language; "—" when unknown. */
export function num(
  language: string,
  value: number | null | undefined,
  decimals = 0,
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  const [whole, fraction] = Math.abs(value).toFixed(decimals).split(".");
  const spanish = isSpanish(language);
  // Spanish groups from five digits on (10.000, but 1240).
  const grouped =
    whole.length > (spanish ? 4 : 3)
      ? whole.replace(/\B(?=(\d{3})+(?!\d))/g, spanish ? "." : ",")
      : whole;
  const sign = value < 0 && Number(Math.abs(value).toFixed(decimals)) !== 0 ? "−" : "";
  return sign + grouped + (fraction ? (spanish ? "," : ".") + fraction : "");
}

/** Watts as `850 W` or `1.24 kW`; "—" when unknown. */
export function watts(language: string, value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  if (Math.abs(value) >= 10000) return `${num(language, value / 1000, 1)} kW`;
  return `${num(language, Math.round(value))} W`;
}

/** A percentage 0..100 as `92 %`; "—" when unknown. */
export function percent(language: string, value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return `${num(language, Math.round(value))} %`;
}

/**
 * Whether hours are written with AM and PM: what the user profile says, or
 * else what the language does.
 */
export function hour12(hass: HomeAssistant | undefined, language: string): boolean {
  const format = hass && hass.locale ? hass.locale.time_format : undefined;
  if (format === "12") return true;
  if (format === "24") return false;
  try {
    const locale = format === "system" ? undefined : language;
    const options = new Intl.DateTimeFormat(locale, { hour: "numeric" }).resolvedOptions();
    if (typeof options.hour12 === "boolean") return options.hour12;
  } catch (error) {
    // An unknown locale: the language decides below.
  }
  return !isSpanish(language);
}

/** Minutes after midnight as `1:30 PM` or `13:30`. */
export function clock(twelve: boolean, minutes: number): string {
  const hour = Math.floor(minutes / 60) % 24;
  const minute = String(Math.floor(minutes % 60)).padStart(2, "0");
  if (!twelve) return `${String(hour).padStart(2, "0")}:${minute}`;
  return `${hour % 12 || 12}:${minute} ${hour < 12 ? "AM" : "PM"}`;
}

/** An hour of an axis: `6 AM` or `06`. */
export function hourTick(twelve: boolean, hour: number): string {
  const value = hour % 24;
  if (!twelve) return String(value).padStart(2, "0");
  return `${value % 12 || 12} ${value < 12 ? "AM" : "PM"}`;
}

/** How long ago a time (ms) was. */
export function ago(language: string, time: number, now: number): string {
  const minutes = Math.max(0, Math.floor((now - time) / 60000));
  if (minutes < 1) return t(language, "ago_now");
  if (minutes < 60) return t(language, "ago_minutes", { minutes });
  const hours = Math.floor(minutes / 60);
  if (hours < 48) return t(language, "ago_hours", { hours });
  return t(language, "ago_days", { days: Math.floor(hours / 24) });
}

export type { Key as TextKey };
