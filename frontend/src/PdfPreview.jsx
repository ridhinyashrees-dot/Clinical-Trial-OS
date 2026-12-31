import { useEffect, useRef, useState } from "react";
import * as pdfjs from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";

pdfjs.GlobalWorkerOptions.workerSrc = workerUrl;

export default function PdfPreview({ url }) {
  const containerRef = useRef(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    let renderTask = null;

    const container = containerRef.current;

    container.replaceChildren();
    setLoading(true);
    setError("");

    const loadingTask = pdfjs.getDocument({
      url,
      isEvalSupported: false,
    });

    async function renderPdf() {
      try {
        const pdf = await loadingTask.promise;

        for (let pageNumber = 1;
          pageNumber <= pdf.numPages;
          pageNumber++) {

          if (cancelled) return;

          const page = await pdf.getPage(pageNumber);

          if (cancelled) return;

          const viewport = page.getViewport({
            scale: 1.5,
          });

          const canvas = document.createElement("canvas");

          canvas.width = Math.ceil(viewport.width);
          canvas.height = Math.ceil(viewport.height);

          canvas.style.display = "block";
          canvas.style.maxWidth = "100%";
          canvas.style.height = "auto";
          canvas.style.margin = "0 auto 20px";
          canvas.style.background = "#ffffff";
          canvas.style.boxShadow =
            "0 2px 10px rgba(0,0,0,0.12)";

          container.appendChild(canvas);

          renderTask = page.render({
            canvasContext: canvas.getContext("2d"),
            canvas,
            viewport,
          });

          await renderTask.promise;
          renderTask = null;

          page.cleanup();
        }
      } catch (err) {
        if (!cancelled) {
          console.error("PDF preview error:", err);

          setError(
            "Unable to preview this PDF. Please download the report to view it."
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    renderPdf();

    return () => {
      cancelled = true;

      renderTask?.cancel();

      loadingTask.destroy().catch(() => {});

      container.replaceChildren();
    };
  }, [url]);

  return (
    <div
      style={{
        height: "70vh",
        overflowY: "auto",
        background: "#e9eef3",
        padding: "20px",
      }}
    >
      {loading && (
        <p style={{ textAlign: "center" }}>
          Loading report...
        </p>
      )}

      {error && (
        <p
          role="alert"
          style={{
            color: "#b91c1c",
            textAlign: "center",
          }}
        >
          {error}
        </p>
      )}

      <div ref={containerRef} />
    </div>
  );
}