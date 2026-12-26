import { useState, type ComponentProps } from "react";
import SuggestField from "./SuggestField";
import { useAlikeArtists } from "./useAlikeArtists";

type ArtistFieldProps = Omit<
  ComponentProps<typeof SuggestField>,
  "alike" | "onChoose" | "closed" | "addLabel"
>;

/** The artist, which can be any name, with those that the art has already. */
export default function ArtistField({ onChange, ...field }: ArtistFieldProps) {
  // Only what is typed is looked for, and not what the field starts with.
  const [typed, setTyped] = useState<string | null>(null);
  const alike = useAlikeArtists(typed);
  return (
    <SuggestField
      {...field}
      alike={alike}
      onChange={(artist) => {
        setTyped(artist);
        onChange(artist);
      }}
      onChoose={(artist) => {
        setTyped(null);
        onChange(artist);
      }}
    />
  );
}
