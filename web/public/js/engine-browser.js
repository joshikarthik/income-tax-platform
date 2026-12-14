// Browser-only start-up: downloads the files built by `npm run build` and starts the engine.
import { startEngine } from './engine.js';

export async function startEngineInBrowser() {
  const { loadPyodide } = await import('../vendor/pyodide/pyodide.mjs');
  const [wheel, rules, filing] = await Promise.all([
    fetch('./engine/taxengine.whl').then((r) => {
      if (!r.ok) throw new Error('engine/taxengine.whl is missing. Run: npm run build');
      return r.arrayBuffer();
    }),
    fetch('./rules.json').then((r) => {
      if (!r.ok) throw new Error('rules.json is missing. Run: npm run build');
      return r.text();
    }),
    fetch('./filing.json').then((r) => {
      if (!r.ok) throw new Error('filing.json is missing. Run: npm run build');
      return r.text();
    }),
  ]);
  return startEngine({
    loadPyodide,
    indexURL: new URL('../vendor/pyodide/', import.meta.url).href,
    wheelBytes: wheel,
    rulebookJson: rules,
    filingJson: filing,
  });
}