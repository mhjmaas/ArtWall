/** Name a type or a color of a mat: in the words for what the TV calls it, or in the
 * TV's own when Artwall does not know it. */
export const matName = (
  { id, name }: { id: string; name: string },
  known: Record<string, string>,
): string => (Object.hasOwn(known, id) ? known[id] : name);
