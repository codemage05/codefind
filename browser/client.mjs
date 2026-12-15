// Browser-only preview. Exported FTS5 frequencies preserve the Python index's weights.
let data;
async function load() {
  if (!data) {
    const response = await fetch("/index.json");
    if (!response.ok) throw new Error("Could not read index");
    data = await response.json();
  }
  return data;
}

export function rank(index, question) {
  const words = new Set(question.toLowerCase().match(/[\p{L}\p{N}]+/gu));
  const terms = [...words].filter(word => !index.stop.includes(word));
  const scores = new Map();
  for (const term of terms.length ? terms : words) {
    const key = term.normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    if (!Object.hasOwn(index.postings, key)) continue;
    const matches = index.postings[key];
    const ratio = (index.docs.length - matches.length + 0.5) / (matches.length + 0.5);
    const idf = ratio > 1 ? Math.log(ratio) : 0.000001;
    for (const [id, frequency] of matches) {
      const length = index.lengths[id];
      const norm = 1.2 * (0.25 + 0.75 * length / index.average);
      const score = idf * (frequency * 2.2 / (frequency + norm));
      scores.set(id, (scores.get(id) || 0) + score);
    }
  }
  // Documents were exported in SQLite's tie-break order.
  return [...scores.keys()].sort((a, b) => scores.get(b) - scores.get(a) || a - b)
    .slice(0, 5).map(id => index.docs[id]);
}

export async function search(question) {
  const index = await load();
  const start = performance.now();
  const results = rank(index, question);
  return {results, ms: performance.now() - start};
}

export async function readSymbol(id) {
  const index = await load();
  const doc = index.docs.find(item => item.id === id);
  return {lines: index.files[doc.path].slice(doc.start - 1, doc.end)};
}
