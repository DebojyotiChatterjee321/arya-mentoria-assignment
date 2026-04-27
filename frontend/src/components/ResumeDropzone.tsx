import { useCallback, useRef, useState } from "react";
import { FileText, Upload, X } from "lucide-react";
import clsx from "clsx";

type Props = {
  disabled: boolean;
  onSubmit: (file: File | null, text: string | null) => void;
};

const ACCEPTED = [".pdf", ".docx", ".txt", ".md"];

export default function ResumeDropzone({ disabled, onSubmit }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState("");
  const [dragActive, setDragActive] = useState(false);
  const [tab, setTab] = useState<"file" | "paste">("file");
  const inputRef = useRef<HTMLInputElement>(null);

  const handleFiles = useCallback((files: FileList | null) => {
    if (!files || !files.length) return;
    const f = files[0];
    const ok = ACCEPTED.some((ext) => f.name.toLowerCase().endsWith(ext));
    if (!ok) {
      alert(`Unsupported file. Use ${ACCEPTED.join(", ")}.`);
      return;
    }
    setFile(f);
  }, []);

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragActive(false);
    handleFiles(e.dataTransfer.files);
  };

  const submit = () => {
    if (tab === "file" && file) onSubmit(file, null);
    else if (tab === "paste" && text.trim()) onSubmit(null, text.trim());
  };

  const canSubmit = !disabled && ((tab === "file" && file) || (tab === "paste" && text.trim().length > 80));

  return (
    <section className="card p-6 md:p-8 max-w-3xl mx-auto">
      <div className="flex gap-1 mb-5 p-1 bg-white/5 rounded-xl w-fit">
        {(["file", "paste"] as const).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={clsx(
              "px-4 py-1.5 rounded-lg text-sm font-medium transition-colors",
              tab === t ? "bg-accent-500 text-white shadow" : "text-ink-200 hover:text-white"
            )}
          >
            {t === "file" ? "Upload file" : "Paste text"}
          </button>
        ))}
      </div>

      {tab === "file" ? (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={onDrop}
          onClick={() => inputRef.current?.click()}
          className={clsx(
            "relative cursor-pointer rounded-2xl border-2 border-dashed transition-colors",
            "px-8 py-12 text-center",
            dragActive
              ? "border-accent-400 bg-accent-500/5"
              : "border-white/10 hover:border-white/25 bg-white/[0.02]"
          )}
        >
          <input
            ref={inputRef}
            type="file"
            accept={ACCEPTED.join(",")}
            className="hidden"
            onChange={(e) => handleFiles(e.target.files)}
          />
          {file ? (
            <div className="flex items-center justify-center gap-3">
              <div className="rounded-xl bg-accent-500/10 border border-accent-500/20 p-3">
                <FileText className="h-6 w-6 text-accent-400" />
              </div>
              <div className="text-left">
                <p className="font-medium text-white">{file.name}</p>
                <p className="text-xs text-ink-300">
                  {(file.size / 1024).toFixed(1)} KB
                </p>
              </div>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setFile(null);
                }}
                className="ml-2 p-1.5 rounded-lg hover:bg-white/10"
                aria-label="Remove file"
              >
                <X className="h-4 w-4 text-ink-300" />
              </button>
            </div>
          ) : (
            <div className="flex flex-col items-center gap-3">
              <div className="rounded-2xl bg-white/5 p-4 border border-white/10 animate-floatY">
                <Upload className="h-7 w-7 text-accent-400" />
              </div>
              <div>
                <p className="font-semibold text-white">Drop your resume here</p>
                <p className="text-sm text-ink-300 mt-1">
                  PDF, DOCX, TXT &middot; up to 5 MB
                </p>
              </div>
            </div>
          )}
        </div>
      ) : (
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Paste the full text of your resume here..."
          rows={10}
          className="w-full rounded-2xl bg-white/[0.03] border border-white/10 p-4
                     text-ink-50 placeholder:text-ink-400 focus:outline-none
                     focus:border-accent-500/40 focus:bg-white/[0.05] resize-y"
        />
      )}

      <div className="mt-5 flex items-center justify-between gap-3">
        <p className="text-xs text-ink-300">
          We do not store the file. Parsed content is kept only for this session.
        </p>
        <button onClick={submit} disabled={!canSubmit} className="btn-primary">
          Find my matches
        </button>
      </div>
    </section>
  );
}
