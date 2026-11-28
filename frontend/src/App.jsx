import { useEffect, useState } from "react";

const API = "http://localhost:8000";

const STATUS_COLORS = {
  AUTO_APPROVED: "#16a34a",
  APPROVED_BY_HUMAN: "#2563eb",
  NEEDS_REVIEW: "#d97706",
  FAILED: "#dc2626",
  PROCESSING: "#7c3aed",
  PENDING: "#6b7280",
};

export default function App() {
  const [pos, setPos] = useState([]);
  const [selected, setSelected] = useState(null);
  const [jsonText, setJsonText] = useState("");
  const [notes, setNotes] = useState("");
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState("");

  const fetchPOs = async () => {
    try {
      const res = await fetch(`${API}/pos`);
      const data = await res.json();
      setPos(data);
    } catch {
      setMessage("Cannot reach FastAPI backend on port 8000.");
    }
  };

  useEffect(() => {
    fetchPOs();
    const timer = setInterval(fetchPOs, 4000);
    return () => clearInterval(timer);
  }, []);

  const handleUpload = async (e) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;

    setUploading(true);
    setMessage("");
    const formData = new FormData();
    for (const file of files) {
      formData.append("files", file);
    }

    try {
      const res = await fetch(`${API}/upload`, {
        method: "POST",
        body: formData,
      });
      const data = await res.json();
      setMessage(
        `Batch ${data.batch_id}: queued ${data.queued_count} file(s)` +
          (data.skipped?.length ? `, skipped ${data.skipped.length} duplicate(s)` : "")
      );
      fetchPOs();
    } catch {
      setMessage("Upload failed. Check if FastAPI is running.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const openReview = (po) => {
    setSelected(po);
    setJsonText(JSON.stringify(po.extracted_json || {}, null, 2));
    setNotes("");
  };

  const handleResolve = async () => {
    try {
      const parsed = JSON.parse(jsonText);
      const res = await fetch(`${API}/pos/${selected.id}/resolve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          extracted_json: parsed,
          correction_notes: notes.trim() || null,
        }),
      });
      if (!res.ok) throw new Error("Resolve failed");
      setMessage(`PO #${selected.id} approved and saved to Vendor Memory.`);
      setSelected(null);
      fetchPOs();
    } catch (err) {
      alert(`Invalid JSON or save error: ${err.message}`);
    }
  };

  return (
    <div style={{ fontFamily: "system-ui, sans-serif", padding: "24px", maxWidth: "1300px", margin: "0 auto" }}>
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "20px" }}>
        <div>
          <h1 style={{ margin: 0 }}>PO Auto-Heal — HITL Portal</h1>
          <p style={{ margin: "4px 0 0", color: "#555" }}>
            Upload Purchase Order PDFs, monitor AI extraction, and resolve exceptions.
          </p>
        </div>
        <label
          style={{
            background: "#111827",
            color: "#fff",
            padding: "10px 16px",
            borderRadius: "6px",
            cursor: "pointer",
            fontWeight: 600,
          }}
        >
          {uploading ? "Uploading..." : "Upload PO PDFs"}
          <input type="file" accept="application/pdf" multiple onChange={handleUpload} style={{ display: "none" }} />
        </label>
      </header>

      {message && (
        <div style={{ padding: "10px 14px", background: "#eff6ff", border: "1px solid #bfdbfe", borderRadius: "6px", marginBottom: "16px" }}>
          {message}
        </div>
      )}

      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "14px" }}>
        <thead>
          <tr style={{ background: "#f3f4f6", textAlign: "left" }}>
            <th style={{ padding: "10px" }}>ID</th>
            <th style={{ padding: "10px" }}>Batch</th>
            <th style={{ padding: "10px" }}>Filename</th>
            <th style={{ padding: "10px" }}>Vendor</th>
            <th style={{ padding: "10px" }}>PO #</th>
            <th style={{ padding: "10px" }}>Status</th>
            <th style={{ padding: "10px" }}>Error / Notes</th>
            <th style={{ padding: "10px" }}>Action</th>
          </tr>
        </thead>
        <tbody>
          {pos.map((po) => (
            <tr key={po.id} style={{ borderBottom: "1px solid #e5e7eb" }}>
              <td style={{ padding: "10px" }}>{po.id}</td>
              <td style={{ padding: "10px" }}>{po.batch_id}</td>
              <td style={{ padding: "10px" }}>{po.filename}</td>
              <td style={{ padding: "10px" }}>{po.vendor_name || "—"}</td>
              <td style={{ padding: "10px" }}>{po.po_number || "—"}</td>
              <td style={{ padding: "10px" }}>
                <span
                  style={{
                    background: STATUS_COLORS[po.status] || "#6b7280",
                    color: "#fff",
                    padding: "3px 8px",
                    borderRadius: "999px",
                    fontSize: "12px",
                    fontWeight: 600,
                  }}
                >
                  {po.status}
                </span>
              </td>
              <td style={{ padding: "10px", color: "#b91c1c", maxWidth: "260px" }}>
                {po.error_message || "—"}
              </td>
              <td style={{ padding: "10px" }}>
                <button
                  onClick={() => openReview(po)}
                  style={{ padding: "6px 12px", cursor: "pointer", borderRadius: "4px", border: "1px solid #d1d5db", background: "#fff" }}
                >
                  Review
                </button>
              </td>
            </tr>
          ))}
          {pos.length === 0 && (
            <tr>
              <td colSpan="8" style={{ padding: "24px", textAlign: "center", color: "#6b7280" }}>
                No Purchase Orders uploaded yet. Click "Upload PO PDFs" to start.
              </td>
            </tr>
          )}
        </tbody>
      </table>

      {selected && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(0,0,0,0.6)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: "24px",
          }}
        >
          <div
            style={{
              background: "#fff",
              borderRadius: "8px",
              width: "95%",
              height: "90%",
              display: "grid",
              gridTemplateColumns: "1fr 1fr",
              gap: "16px",
              padding: "16px",
            }}
          >
            <iframe
              title="PO PDF"
              src={`${API}/pos/${selected.id}/pdf`}
              style={{ width: "100%", height: "100%", border: "1px solid #e5e7eb", borderRadius: "6px" }}
            />
            <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <h3 style={{ margin: 0 }}>Review: {selected.filename}</h3>
                <button onClick={() => setSelected(null)} style={{ cursor: "pointer" }}>Close</button>
              </div>
              {selected.error_message && (
                <div style={{ padding: "8px", background: "#fef2f2", color: "#b91c1c", borderRadius: "4px", fontSize: "13px" }}>
                  {selected.error_message}
                </div>
              )}
              <textarea
                value={jsonText}
                onChange={(e) => setJsonText(e.target.value)}
                style={{ flex: 1, fontFamily: "monospace", fontSize: "13px", padding: "10px", borderRadius: "6px", border: "1px solid #d1d5db" }}
              />
              <input
                type="text"
                placeholder="Vendor Memory note (e.g., 'Tax is included in unit price for this vendor')"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                style={{ padding: "10px", borderRadius: "6px", border: "1px solid #d1d5db" }}
              />
              <button
                onClick={handleResolve}
                style={{ padding: "10px", background: "#16a34a", color: "#fff", border: "none", borderRadius: "6px", fontWeight: 600, cursor: "pointer" }}
              >
                Approve & Save to Vendor Memory
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}