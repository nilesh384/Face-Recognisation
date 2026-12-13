export async function* readSseData<T>(
  reader: ReadableStreamDefaultReader<Uint8Array>,
): AsyncGenerator<T> {
  const decoder = new TextDecoder();
  let buffer = "";

  const parseFrame = (frame: string): T | undefined => {
    const data = frame
      .split(/\r?\n/)
      .filter((line) => line.startsWith("data:"))
      .map((line) => line.slice(5).replace(/^ /, ""))
      .join("\n");
    if (!data) return undefined;
    return JSON.parse(data) as T;
  };

  while (true) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });

    let separator = /\r?\n\r?\n/.exec(buffer);
    while (separator?.index !== undefined) {
      const frame = buffer.slice(0, separator.index);
      buffer = buffer.slice(separator.index + separator[0].length);
      const event = parseFrame(frame);
      if (event !== undefined) yield event;
      separator = /\r?\n\r?\n/.exec(buffer);
    }

    if (done) {
      const event = parseFrame(buffer);
      if (event !== undefined) yield event;
      return;
    }
  }
}
