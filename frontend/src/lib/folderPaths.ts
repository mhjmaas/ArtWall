/** The parts of a folder's path, which the art root has none of. */

export const pathLabel = (folder: string) => folder.split("/").join(" / ");
export const folderName = (folder: string) =>
  folder.slice(folder.lastIndexOf("/") + 1);
export const parentOf = (folder: string) =>
  folder.slice(0, Math.max(0, folder.lastIndexOf("/")));
