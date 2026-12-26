/** Whether what is dragged has files, as far as a browser tells before it is dropped. */
export function carriesFiles(event: DragEvent): boolean {
  return event.dataTransfer?.types.includes("Files") ?? false;
}

/** Have the browser leave files alone that are dropped where nothing takes them. By
 * itself it leaves Artwall to show the file. What does take them registers later, and
 * so has the last word about the effect. */
export function ignoreDroppedFiles(): void {
  const ignore = (event: DragEvent) => {
    if (carriesFiles(event)) {
      event.preventDefault();
      if (event.dataTransfer) {
        event.dataTransfer.dropEffect = "none";
      }
    }
  };
  for (const type of ["dragenter", "dragover", "drop"] as const) {
    window.addEventListener(type, ignore);
  }
}
