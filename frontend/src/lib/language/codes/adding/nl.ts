import type { WordsOf } from "@/lib/language/codes/list";
import { called } from "@/lib/language/labels/nl";
import { dutch } from "@/lib/language/writing";

const { number, titled } = dutch;

export const adding: WordsOf<"adding"> = {
  "format-unknown": titled({
    title: "Artwall kan dit bestand niet lezen",
    advice: "Kies een JPEG, PNG, WebP, TIFF, GIF of BMP.",
  }),
  "format-not-read": ({ format }) =>
    titled({
      title: `Artwall kan ${format} niet lezen`,
      advice: "Sla de afbeelding eerst op als JPEG, en kies die dan.",
    }),
  "picture-damaged": titled({
    title: "Deze afbeelding kan niet worden gelezen",
    advice: "Misschien is het bestand beschadigd.",
  }),
  "picture-too-large": ({ megabytes, most }) =>
    titled({
      title: `Dit bestand is ${number(megabytes)} MB`,
      advice: `Artwall neemt bestanden aan tot ${number(most)} MB.`,
    }),
  "picture-over-limit": ({ most }) =>
    titled({
      title: `Dit bestand is meer dan ${number(most)} MB`,
      advice: `Artwall neemt bestanden aan tot ${number(most)} MB.`,
    }),
  "too-many-pixels": ({ megapixels, most }) =>
    titled({
      title: `Deze afbeelding heeft ${number(megapixels)} megapixels`,
      advice: `Artwall neemt afbeeldingen aan tot ${number(most)} megapixels.`,
    }),
  "disk-almost-full": ({ least }) =>
    titled({
      title: "De schijf van Artwall zelf is bijna vol",
      advice:
        "Maak ruimte op de schijf waar Artwall de catalogus bewaart, en probeer het opnieuw.",
      note: `Artwall neemt geen afbeelding aan als er minder dan ${number(least)} MB vrij zou blijven.`,
    }),
  "art-folder-empty": titled({
    title: "Je kunstmap is nu leeg",
    advice:
      "Artwall kent de kunst die hier hing, en vindt er niets van. Kijk of de schijf met je kunst is aangesloten, en probeer het opnieuw.",
    note: "Tot dan voegt Artwall niets toe, zodat je afbeelding niet op de verkeerde plek terechtkomt.",
    sentence:
      "Je kunstmap is nu leeg, dus misschien is de schijf niet aangesloten. Kijk dat na, en probeer het opnieuw.",
  }),
  "picture-gone": "Deze afbeelding is er niet meer.",
  "folder-refused":
    "Kunst in deze map zou nooit aan de muur hangen. Kies een andere map.",
  "folder-name-skipped":
    "Artwall slaat mappen met deze naam over, dus de afbeelding zou nooit hangen. Kies een andere naam.",
  "folder-name-unusable":
    "Een map kan niet zo heten. Gebruik letters of cijfers.",
  "folder-gone": ({ folder }) =>
    `${called(folder)} is er nu niet. Misschien is de schijf niet aangesloten. Kies een andere map, of probeer het opnieuw.`,
  "folder-shut": ({ folder }) =>
    `Artwall kan niet schrijven in ${called(folder)}. Kies een andere map, of sta het toe en probeer het opnieuw.`,
  "folder-full": ({ folder }) =>
    `De schijf met ${called(folder)} is vol. Maak ruimte en probeer het opnieuw, of kies een map op een andere schijf.`,
  "kind-missing":
    "Kies wat deze afbeelding is. De map is nog door niemand gemarkeerd.",
  "holds-missing": "Kies wat er in deze map zit.",
  "known-otherwise":
    "Wat Artwall over deze afbeelding weet, is net veranderd. Bekijk de gegevens, en probeer het opnieuw.",
  "own-disk-full":
    "De schijf van Artwall zelf is bijna vol. Maak ruimte op de schijf waar Artwall de catalogus bewaart, en probeer het opnieuw.",
  "crop-refused":
    "Dit deel kan niet uit de afbeelding worden gesneden. Ga terug en snijd de afbeelding opnieuw bij.",
};
