// Per-video look (docs/10 section 5c, gate G12). The channel theme (tokens.ts) is the brand; the look is how one
// video wears it. Owner feedback 2026-11-20: video 002 looked like a copy of 001 with another topic, so each video
// sets shots.json "look" and G12 requires at least half of these slots to differ from the previous video.
import { LOOK_SET } from "./theme.gen";

export const LOOK_DEFAULT = {
  accent: "marker",     // marker (theme signature) | cyan | orange | lime: highlighter, kickers, tags, big numbers
  paper: "newsprint",   // newsprint (theme paper) | slate (cool grey) | kraft (brown)
  chapter: "numeral",   // numeral (giant numeral on paper) | slate (ink card, outline numeral, accent bar) | band (accent band wipes across ink)
  ledger: "stamps",     // stamps (paper table, rubber stamps) | tally (ink, accent bars, values in mono)
  number: "center",     // center (odometer, centered) | split (left-aligned, drawn rule, label below) | tag (swinging price tag)
  kinetic: "slam",      // slam (words slam up) | focus (centered, words sharpen out of a blur, accent underline) | type (typed with a caret, accent blocks)
  photo: "print",       // print (taped, tilted print) | plate (straight plate, thin accent frame, mono caption)
  grade: "neutral",     // neutral | warm | cool | mono: color grade on photos and footage
};
export type Look = typeof LOOK_DEFAULT;
export const LOOK: Look = { ...LOOK_DEFAULT, ...(LOOK_SET as Partial<Look>) };

export const GRADE: Record<string, string | undefined> = {
  neutral: undefined,
  warm: "sepia(0.18) saturate(1.12) contrast(1.04)",
  cool: "saturate(0.82) hue-rotate(-10deg) contrast(1.08) brightness(0.97)",
  mono: "grayscale(0.75) contrast(1.15)",
};
