const LONGEST_SIDE = 3000;
const THUMB_WIDTH = 270;
/** The server takes 4 MB. */
const MAX_BYTES = 3_900_000;

export interface Photo {
  /** What is sent to the server. */
  file: Blob;
  thumb: string;
}

/** Makes the photo small enough to send. Browsers turn it the right way up on their own. */
export async function readPhoto(source: Blob): Promise<Photo> {
  let image: ImageBitmap;
  try {
    image = await createImageBitmap(source);
  } catch (error) {
    throw new Error("This file is not a photo, or the browser cannot read it.", { cause: error });
  }
  const canvas = scaled(image, LONGEST_SIDE / Math.max(image.width, image.height));
  const thumb = scaled(image, THUMB_WIDTH / image.width).toDataURL("image/jpeg", 0.8);
  image.close();
  for (const quality of [0.9, 0.75, 0.5]) {
    const file = await toBlob(canvas, "image/jpeg", quality);
    if (file.size <= MAX_BYTES) return { file, thumb };
  }
  throw new Error("This photo is too large to send.");
}

function scaled(image: ImageBitmap, scale: number): HTMLCanvasElement {
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(image.width * Math.min(scale, 1)));
  canvas.height = Math.max(1, Math.round(image.height * Math.min(scale, 1)));
  const context = canvas.getContext("2d")!;
  context.fillStyle = "#fff";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.imageSmoothingQuality = "high";
  context.drawImage(image, 0, 0, canvas.width, canvas.height);
  return canvas;
}

export function toBlob(canvas: HTMLCanvasElement, type: string, quality?: number): Promise<Blob> {
  return new Promise((resolve, reject) =>
    canvas.toBlob(
      (blob) => (blob ? resolve(blob) : reject(new Error("The browser could not save the picture."))),
      type,
      quality,
    ),
  );
}
