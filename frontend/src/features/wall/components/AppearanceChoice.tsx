import type { LightChoice, Lights } from "@/features/wall/hooks/useLights";

const CHOICES: { choice: LightChoice; name: string }[] = [
  { choice: "daylight", name: "Light" },
  { choice: "evening", name: "Dark" },
  { choice: "device", name: "Auto" },
];

/** Choose whether the whole app is light or dark, or follows the device. */
export default function AppearanceChoice({ lights }: { lights: Lights }) {
  return (
    <section className="menu-section menu-appearance">
      <h2>Appearance</h2>
      <div className="segments" role="radiogroup" aria-label="Appearance">
        {CHOICES.map(({ choice, name }) => (
          <label key={choice}>
            <input
              type="radio"
              name="appearance"
              checked={lights.choice === choice}
              onChange={() => lights.choose(choice)}
            />
            {name}
          </label>
        ))}
      </div>
    </section>
  );
}
