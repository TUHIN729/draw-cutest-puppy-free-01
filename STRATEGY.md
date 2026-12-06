# Strategy — Draw the Cutest Puppy

## How the entry is judged

An AI judge compares puppy images pairwise and picks the cuter one each
time. The highest win rate wins. The judge weighs, in order: (1) cuteness at
first glance, (2) craft — composition, colour and detail, (3) originality,
(4) fit to the theme. There is no tie: every pair is decided, in both orders,
with a margin from 1 to 5. So the entry must win the *first glance*, not a
careful second look — it has to read as adorable at thumbnail size, in a
fraction of a second, against hundreds of other puppies.

## What I built

A golden-retriever puppy, drawn entirely with code by a small stdlib-only
vector renderer written for this entry (`main.py`: scanline fills with
analytic edge anti-aliasing, Catmull-Rom smoothed outlines, hand-rolled PNG
encoding — no PIL, because the grading sandbox runs `python:3.13-slim`,
which ships no imaging library).

## Choices made to win the first glance

- **Oversized glossy eyes.** The eyes are the largest feature of the face,
  dark brown with a big white highlight and a second sparkle, ringed in warm
  brown. Big eyes are the single strongest "aww" trigger, and they survive
  downscaling to a thumbnail.
- **Head tilt.** The whole head group is rotated about 6 degrees. A tilted
  head reads as curiosity and makes the puppy feel alive instead of posed
  symmetrically like a logo.
- **Warm golden palette on a warm cream background.** Golden fur
  (#F2BE6B) against a peach-cream gradient with a soft halo glow makes the
  puppy pop without a single cold or grey tone anywhere. A grey dog
  silhouette is the most common failure mode in this field; this entry is
  warm end to end.
- **One memorable detail, not five.** A red polka-dot bandana with a knot
  and tails gives the puppy a character and a strong colour accent. A tiny
  white daisy tucked behind one ear and a little pink tongue are the second
  and third charms, but the bandana is the one detail a judge remembers
  when the pair is gone.
- **Clean, centred composition.** The puppy fills most of the frame,
  face high, paws at the bottom, tail wagging at the side. Nothing competes
  with the face: the background holds only faint paw prints, a few small
  hearts and sparkles, all low-contrast.
- **No text in the image.** The brief is "show cuteness, don't explain it";
  text would only distract the judge from the puppy.

## Risks and mitigations

- **Sandbox has no PIL.** Mitigated by writing the renderer in pure
  stdlib Python (`math`, `struct`, `zlib` only). Verified locally in 1
  second; the program runs in well under the 60-second wall budget.
- **Gate: PNG ≤ 1 MiB, ≤ 1024 px.** Output is 1024×1024 and about 79 KB.
- **Thumbnail legibility.** Checked by viewing the render: eyes, nose,
  bandana and tongue are all readable at small size; the ears and tail
  give the silhouette a clear puppy outline.
- **Originality.** Every line of the drawing program was written fresh in
  this session for this bounty; no photo, artwork or earlier entry was
  copied.

## Iteration

First render: the ears were hidden behind the head circle and the daisy
was invisible, and the tail curled like a question mark. Revised the ear
outlines so they stick out past the head silhouette, moved the daisy to
peek out from behind the ear, simplified the tail into a plump wagging
curve, flattened the forehead tuft, and removed the grey claw dots that
read as dirt on the paws. The second render is the submitted image.
