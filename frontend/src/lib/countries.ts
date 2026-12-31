export const COUNTRY_NAMES: Record<string, string> = {
  MULTIPLE: "Multiple Countries",
  ONLINE: "Online",
  US: "United States",
  GB: "United Kingdom",
  DE: "Germany",
  FR: "France",
  JP: "Japan",
  AU: "Australia",
  CA: "Canada",
  CH: "Switzerland",
  SE: "Sweden",
  NL: "Netherlands",
  HU: "Hungary",
  TR: "Turkey",
  CN: "China",
  KR: "South Korea",
  SG: "Singapore",
  NZ: "New Zealand",
  IE: "Ireland",
  IT: "Italy",
  ES: "Spain",
  NO: "Norway",
  FI: "Finland",
  DK: "Denmark",
  BE: "Belgium",
  AT: "Austria",
  ET: "Ethiopia",
  KE: "Kenya",
  NG: "Nigeria",
  GH: "Ghana",
  ZA: "South Africa",
  EG: "Egypt",
  IN: "India",
  PK: "Pakistan",
  BD: "Bangladesh",
  BR: "Brazil",
  MX: "Mexico",
};

export function countryLabel(code: string): string {
  const upper = (code || "").toUpperCase();
  return COUNTRY_NAMES[upper] || upper;
}

export function formatDeadline(dateStr: string | null, type: string): string {
  if (dateStr) {
    const dt = new Date(dateStr + "T00:00:00");
    return dt.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  }
  const map: Record<string, string> = {
    rolling: "Rolling",
    varies_by_uni: "Varies by uni",
    closed: "Closed",
    tba: "TBA",
  };
  return map[type] || "TBA";
}

export function formatFunding(type: string): string {
  const map: Record<string, string> = {
    full: "Full Funding",
    tuition_only: "Tuition Only",
    partial: "Partial",
    stipend_only: "Stipend",
    unknown: "See Details",
  };
  return map[type] || type;
}

export function formatAuthority(tier: string): string {
  const map: Record<string, string> = {
    official_gov: "Official Gov",
    university: "University",
    foundation: "Foundation",
    aggregator: "Aggregator",
  };
  return map[tier] || tier;
}
