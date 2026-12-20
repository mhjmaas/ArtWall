import type { Artwork } from "./api";

export interface WallLayoutProps {
  items: Artwork[];
  busy: boolean;
  hasMore: boolean;
  onOpenDetail: (artworkId: string) => void;
  onFavoriteChange: (artwork: Artwork) => void;
  onLoadMore: () => void;
}
