export interface Artwork {
  id: string;
  sha256: string;
  relative_path: string;
  title: string;
  artist: string | null;
  year: number | null;
  width: number | null;
  height: number | null;
  orientation: number | null;
  format: string | null;
  file_size: number;
  modified_at: number;
  thumbnail_url: string;
  original_url: string;
}

export interface ArtworkPage {
  items: Artwork[];
  total: number;
  limit: number;
  offset: number;
  next_offset: number | null;
  has_more: boolean;
  error?: string;
}

export interface RescanPage extends ArtworkPage {
  status: string;
  count: number;
  scanned: number;
  committed_at: number;
}

export async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, options);
  if (!response.ok) {
    throw new Error(`Request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
