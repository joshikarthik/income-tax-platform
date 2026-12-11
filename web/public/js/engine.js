// Runs the real Python tax engine inside the browser, using Pyodide (Python compiled to WebAssembly).
// This file only receives what it needs as arguments, so the same code works in a browser and in
// Node (where the tests run).

/**
 * @param {object} options
 * @param {Function} options.loadPyodide  Pyodide's start-up function
 * @param {string} [options.indexURL]     folder holding the Pyodide files (browser only)
 * @param {ArrayBuffer|Uint8Array} options.wheelBytes  the packaged engine
 * @param {string} options.rulesJson      the tax rules as JSON text
 */
export async function startEngine({ loadPyodide, indexURL, wheelBytes, rulesJson }) {
  const pyodide = await loadPyodide(indexURL ? { indexURL } : {});
  // A "wheel" is a zipped Python package. Unpacking it makes `import taxengine` work.
  pyodide.unpackArchive(new Uint8Array(wheelBytes), 'wheel');
  const calculateJson = pyodide.runPython(
    'from taxengine.webapi import calculate_json\ncalculate_json',
  );
  return {
    /** Send a request object, get the engine's answer object back. */
    calculate(request) {
      return JSON.parse(calculateJson(JSON.stringify(request), rulesJson));
    },
  };
}