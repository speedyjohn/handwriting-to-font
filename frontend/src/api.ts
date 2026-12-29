import type { Outline } from "./shape";
import type { Box } from "./sheets";

export interface Glyph extends Box {
  outlines: Outline[];
}

export interface Reading {
  sheet: number;
  boxes: number;
  /** How thick the pen was, in millimetres. */
  pen: number;
  glyphs: Glyph[];
}

export async function readSheet(photo: Blob): Promise<Reading> {
  return (await (await send("/api/read", picture(photo))).json()) as Reading;
}

export async function traceDrawing(drawing: Blob): Promise<Outline[]> {
  const answer = await send("/api/draw", picture(drawing));
  return ((await answer.json()) as { outlines: Outline[] }).outlines;
}

export async function buildFont(
  name: string,
  gap: number,
  glyphs: Glyph[],
  signal?: AbortSignal,
): Promise<ArrayBuffer> {
  const body = JSON.stringify({ name, gap, glyphs });
  const headers = { "Content-Type": "application/json" };
  return (await send("/api/font", { body, headers, signal: signal ?? null })).arrayBuffer();
}

function picture(file: Blob): RequestInit {
  const body = new FormData();
  body.append("picture", file, "picture");
  return { body };
}

async function send(path: string, request: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(path, { method: "POST", ...request });
  } catch (error) {
    if (request.signal?.aborted) throw error;
    throw new Error("Could not reach the server. Check your connection and try again.", { cause: error });
  }
  if (response.ok) return response;
  const { detail } = (await response.json().catch(() => ({}))) as { detail?: unknown };
  throw new Error(typeof detail === "string" ? detail : "The server could not do this. Try again.");
}
