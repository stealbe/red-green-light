/** Lane IDs the visitor can drive: the whole zone in mode B, one lane per tracked player in A. */
export function lanesFor(mode: "A" | "B", playerCount: number): string[] {
  return mode === "B" ? ["zone"] : Array.from({ length: playerCount }, (_, i) => `track-${i + 1}`)
}
