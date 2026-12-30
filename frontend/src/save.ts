export function saveFile(data: BlobPart, type: string, name: string): void {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([data], { type }));
  link.download = name.replace(/[\\/:*?"<>|]/g, "");
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
