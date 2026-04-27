type Handler = (event: string, data: any) => void;

export type StreamHandle = {
  abort: () => void;
};

export async function streamMatch(
  formData: FormData,
  onEvent: Handler,
  onError: (err: Error) => void
): Promise<StreamHandle> {
  const controller = new AbortController();

  const run = async () => {
    try {
      const res = await fetch("/api/match-jobs", {
        method: "POST",
        body: formData,
        signal: controller.signal,
      });

      if (!res.ok || !res.body) {
        const detail = await res.text().catch(() => "");
        throw new Error(`Request failed (${res.status}): ${detail || res.statusText}`);
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        let sepIndex;
        while ((sepIndex = buffer.indexOf("\n\n")) !== -1) {
          const raw = buffer.slice(0, sepIndex);
          buffer = buffer.slice(sepIndex + 2);
          const parsed = parseFrame(raw);
          if (parsed) onEvent(parsed.event, parsed.data);
        }
      }
    } catch (err) {
      if ((err as Error).name === "AbortError") return;
      onError(err as Error);
    }
  };

  run();

  return { abort: () => controller.abort() };
}

function parseFrame(raw: string): { event: string; data: any } | null {
  let event = "message";
  const dataLines: string[] = [];

  for (const line of raw.split("\n")) {
    if (!line || line.startsWith(":")) continue;
    if (line.startsWith("event:")) {
      event = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trim());
    }
  }

  if (!dataLines.length) return null;
  const dataStr = dataLines.join("\n");
  try {
    return { event, data: JSON.parse(dataStr) };
  } catch {
    return { event, data: dataStr };
  }
}
