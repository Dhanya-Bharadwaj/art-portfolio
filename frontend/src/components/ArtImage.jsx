import { useState } from "react";
import { PHONE_QUERY, coverOf, isPhone, photo } from "../format";

// Shows the right photo for the screen: the "mobile" file on phones, the "desktop" file on bigger screens.
// If that file is missing it tries the other one, and if both are missing, a coloured placeholder.
// image = one { desktop, mobile } block (defaults to the artwork's cover photo).
// small = true is for tiny thumbnails (cart, photo strip): always the light phone-size file.
// priority = true is for the first big picture people see, so it is fetched before everything else.
export default function ArtImage({ art, image, priority = false, small = false }) {
  const [stage, setStage] = useState(0); // 0 = right photo for this screen, 1 = the other file, 2 = placeholder
  const { desktop, mobile } = photo(image || coverOf(art));
  const alt = art.medium ? `${art.title}, ${art.medium}` : art.title;

  if (stage >= 2 || (!desktop && !mobile)) {
    return (
      <div className="art-fallback" style={{ "--accent": art.accent }} role="img" aria-label={art.title}>
        <span>{art.title}</span>
      </div>
    );
  }
  const common = {
    alt,
    loading: priority ? "eager" : "lazy",
    fetchpriority: priority ? "high" : undefined,
    decoding: "async",
    draggable: "false",
    onError: () => setStage((s) => (s === 0 && desktop !== mobile ? 1 : 2)),
  };
  if (small) return <img {...common} src={stage === 0 ? mobile : desktop} />;
  if (stage === 1) return <img {...common} src={isPhone() ? desktop : mobile} />;
  return (
    <picture>
      <source media={PHONE_QUERY} srcSet={mobile} />
      <img {...common} src={desktop} />
    </picture>
  );
}
