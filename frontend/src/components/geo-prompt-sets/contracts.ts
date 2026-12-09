export type PromptSet = { id: string; workspace_id: number; name: string; prompts: string[] };
// Preserve current comma-separated scan semantics, including whitespace trimming.
export function parsePrompts(input: string): string[] {
  return input.split(',').map(p => p.trim()).filter(Boolean);
}
export function promptInput(set: PromptSet): string { return set.prompts.join(', '); }
export function searchSets(sets: PromptSet[], query: string): PromptSet[] {
  const needle = query.trim().toLocaleLowerCase('vi');
  return sets.filter(s => [s.name, ...s.prompts].some(v => v.toLocaleLowerCase('vi').includes(needle)));
}
export function validScanPrompts(prompts: string[]): boolean {
  return prompts.length <= 15 && prompts.every(p => p.trim() && Array.from(p).length <= 2000);
}
export function validSet(name: string, prompts: string[]): boolean {
  return !!name.trim() && Array.from(name.trim()).length <= 100 && !/[\x00-\x1f]/.test(name)
    && prompts.length > 0 && prompts.length <= 50
    && prompts.every(p => p.trim() && Array.from(p).length <= 2000) && prompts.every(p => !/[,\r\n]/.test(p));
}
