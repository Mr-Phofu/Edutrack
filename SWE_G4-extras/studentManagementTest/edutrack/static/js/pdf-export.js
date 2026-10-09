/**
 * PDF EXPORT - html2pdf.js wrapper.
 * Snapshots one element (by id) to a downloadable A4 PDF. If the html2pdf CDN
 * script is unavailable, falls back to the browser print dialog so the button
 * is never dead.
 */
window.exportPdf = function (elementId, filename) {
  var element = document.getElementById(elementId);

  if (!element || typeof html2pdf === "undefined") {
    window.print();
    return;
  }

  // Hide anything marked data-html2canvas-ignore (the export button itself).
  html2pdf()
    .set({
      margin: 10,
      filename: filename || "edutrack-report.pdf",
      html2canvas: { scale: 2 },
      jsPDF: { unit: "mm", format: "a4", orientation: "portrait" },
    })
    .from(element)
    .save();
};
