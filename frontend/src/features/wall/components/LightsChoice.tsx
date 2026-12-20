import type { LightChoice, Lights } from "@/features/wall/hooks/useLights";
import { MenuSection } from "./WallMenu";

const CHOICES: { choice: LightChoice; name: string }[] = [
  { choice: "daylight", name: "Daylight" },
  { choice: "evening", name: "Evening" },
  { choice: "device", name: "Match device" },
];

/** Choose the light that the whole app is in. */
export default function LightsChoice({ lights }: { lights: Lights }) {
  return (
    <MenuSection title="Lights">
      <div className="segments" role="radiogroup" aria-label="Lights">
        {CHOICES.map(({ choice, name }) => (
          <label key={choice}>
            <input
              type="radio"
              name="lights"
              checked={lights.choice === choice}
              onChange={() => lights.choose(choice)}
            />
            {name}
          </label>
        ))}
      </div>
    </MenuSection>
  );
}
