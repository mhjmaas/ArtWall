import type { LightChoice, Lights } from "@/features/wall/hooks/useLights";
import { messages } from "@/features/wall/messages";
import { useMessages } from "@/hooks/useMessages";

const CHOICES: LightChoice[] = ["daylight", "evening", "device"];

/** Choose whether the whole app is light or dark, or follows the device. */
export default function AppearanceChoice({ lights }: { lights: Lights }) {
  const { title, names } = useMessages(messages).appearance;
  return (
    <section className="menu-section menu-appearance">
      <h2>{title}</h2>
      <div className="segments" role="radiogroup" aria-label={title}>
        {CHOICES.map((choice) => (
          <label key={choice}>
            <input
              type="radio"
              name="appearance"
              checked={lights.choice === choice}
              onChange={() => lights.choose(choice)}
            />
            {names[choice]}
          </label>
        ))}
      </div>
    </section>
  );
}
