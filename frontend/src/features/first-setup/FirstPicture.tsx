import StepPanel from "./StepPanel";

/** The first step without any art: the two ways to get the first picture. */
export default function FirstPicture({ onAdd }: { onAdd: () => void }) {
  return (
    <StepPanel title="Start with your first picture">
      <ul className="first-ways">
        <li>
          <div>
            <h3>From this device</h3>
            <p>
              A photo or a picture that you have. You can crop it for your
              Frame, and say what it is.
            </p>
          </div>
          <button
            type="button"
            className="button button-filled"
            onClick={onAdd}
          >
            Add a picture
          </button>
        </li>
        <li>
          <div>
            <h3>From your art folder</h3>
            <p>
              Copy your art into it. Artwall notices that by itself, and then
              you mark the folders here.
            </p>
          </div>
          <p role="status">No pictures yet</p>
        </li>
      </ul>
      <p className="first-warning">
        <b>Did you expect art here?</b> Check that the drive with your art is
        connected before you add anything.
      </p>
    </StepPanel>
  );
}
