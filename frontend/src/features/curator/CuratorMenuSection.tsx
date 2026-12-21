import { followInPage, type PageLink } from "@/lib/navigation/routing";
import { useStoredModel } from "./useStoredModel";

/** In the menu: what the Curator works with, and the way to its page. */
export default function CuratorMenuSection({ link }: { link: PageLink }) {
  // Without the line, which only says more, the way to the page still works.
  const { model } = useStoredModel();
  return (
    <section className="menu-section">
      <h2>Curator</h2>
      {model && (
        <p>
          {model.connected
            ? `Works with ${model.model}`
            : "No model connected yet"}
        </p>
      )}
      <a
        href={link.href}
        className="button w-full"
        onClick={followInPage(link.onOpen)}
      >
        {link.name}
      </a>
    </section>
  );
}
