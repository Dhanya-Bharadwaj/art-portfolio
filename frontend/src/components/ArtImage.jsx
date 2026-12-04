import { useState } from "react";
import { optimizedSrc, optimizedSrcSet } from "../format";

// "sizes" tells the browser how wide the picture is on screen, so it downloads the smallest copy that still looks sharp.
const CARD_SIZES = "(max-width: 700px) 50vw, 400px";

// Shows a small, fast copy of the picture (made by tools/optimize_images.py).
// If that copy is missing it uses the original file, and if that is missing too, a coloured placeholder.
// priority = true is for the first big picture people see, so it is fetched before everything else.
export default function ArtImage({ art, sizes = CARD_SIZES, priority = false }) {
  const [stage, setStage] = useState(0); // 0 = small copies, 1 = original file, 2 = placeholder
  const alt = art.medium ? `${art.title}, ${art.medium}` : art.title;

  if (stage >= 2) {
    return (
      <div className="art-fallback" style={{ "--accent": art.accent }} role="img" aria-label={art.title}>
        <span>{art.title}</span>
      </div>
    );
  }
  const small = stage === 0;
  return (
    <img
      src={small ? optimizedSrc(art.image, 960) : art.image}
      srcSet={small ? optimizedSrcSet(art.image) : undefined}
      sizes={small ? sizes : undefined}
      alt={alt}
      loading={priority ? "eager" : "lazy"}
      fetchpriority={priority ? "high" : undefined}
      decoding="async"
      draggable="false"
      onError={() => setStage((s) => s + 1)}
    />
  );
}
