// Runs the real Python tax engine inside the browser, using Pyodide (Python compiled to WebAssembly).
// This file only receives what it needs as arguments, so the same code works in a browser and in
// Node (where the tests run).

/**
 * @param {object} options
 * @param {Function} options.loadPyodide  Pyodide's start-up function
 * @param {string} [options.indexURL]     folder holding the Pyodide files (browser only)
 * @param {ArrayBuffer|Uint8Array} options.wheelBytes  the packaged engine
 * @param {string} options.rulebookJson   every year's tax rules, as JSON text keyed by income year
 */
export async function startEngine({ loadPyodide, indexURL, wheelBytes, rulebookJson }) {
  const book = JSON.parse(rulebookJson);
  const years = Object.keys(book).sort();
  // The Python side takes one year's rules as JSON text, so prepare that text once per year.
  const rulesTextByYear = Object.fromEntries(years.map((y) => [y, JSON.stringify(book[y])]));

  const pyodide = await loadPyodide(indexURL ? { indexURL } : {});
  // A "wheel" is a zipped Python package. Unpacking it makes `import taxengine` work.
  pyodide.unpackArchive(new Uint8Array(wheelBytes), 'wheel');
  const calculateJson = pyodide.runPython(
    'from taxengine.webapi import calculate_json\ncalculate_json',
  );
  const reconcileJson = pyodide.runPython(
    'from taxengine.webapi import reconcile_json\nreconcile_json',
  );

  return {
    /** The years we have rules for, oldest first, with the Act each falls under. */
    years() {
      return years.map((year) => ({
        year,
        law: book[year].law,
        assessmentYear: book[year].assessment_year ?? null,
        sources: book[year].sources,
      }));
    },
    /** Send a request object and a year, get the engine's answer object back. */
    calculate(request, year) {
      if (!(year in rulesTextByYear)) {
        return { ok: false, error: `There are no rules for ${year}. Known years: ${years.join(', ')}.` };
      }
      return JSON.parse(calculateJson(JSON.stringify(request), rulesTextByYear[year]));
    },
    /** Compare two CSV files (as text): your records and the department's statement. */
    reconcile(recordsCsv, statementCsv) {
      return JSON.parse(reconcileJson(recordsCsv, statementCsv));
    },
  };
}