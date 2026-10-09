// Load the bundled PDF reader only when the user opens a PDF.
(() => {
  let loading;
  globalThis.scienceLoadPDF = () => loading ??= import('/science/workspace/pdf.mjs').then(pdf => {
    pdf.GlobalWorkerOptions.workerSrc='/science/workspace/pdf.worker.mjs';
    return pdf;
  });
})();
