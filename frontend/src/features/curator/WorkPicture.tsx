import { thumbnailOf } from "./queueApi";

/** The work that the Curator is at, whole in a black frame of its own shape. */
export default function WorkPicture({
  work,
  className = "",
}: {
  work: { id: string; title: string };
  className?: string;
}) {
  return (
    <div className={`queue-picture ${className}`}>
      <div className="queue-frame">
        <img src={thumbnailOf(work.id, "large")} alt={work.title} />
      </div>
    </div>
  );
}
