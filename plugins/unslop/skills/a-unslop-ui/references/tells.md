Use this list to review a page that looks AI-made and to interpret matches in its source. These are common AI habits, not matters of taste. The house rules are the three in `SKILL.md`.

## What only the rendered page shows

Open both captures beside the reference. Name the first action you see. Trace a parent heading to its children. If a badge draws attention away, remove it and compare.

Try the longest customer name or button label. Compare both states for clipped text, uneven gutters and controls slipping under other elements.

## Named patterns

- **Coloured side bars.** A stripe gives every selection or notice the same edge. Show state with tint, weight, an icon or a thin full border.
- **Thick edges on rounded cards.** A coloured rim bends the brand line around the corners. Move it inside as a straight rule or use colour on links and focus.
- **Eyebrows above titles.** A small label, often all caps with a short line, gives each heading the same preamble. Move wayfinding into navigation.
- **Cream, display serif and terracotta.** The combination suggests the same magazine across products. Draw colour and type from the project's reference.
- **Near-black with acid green or vermilion.** One hot accent gives unrelated sites the same poster treatment. Use the product palette to distinguish actions.
- **Hairline broadsheet.** Save newspaper columns and fine rules for pages where readers scan several stories side by side.
- **Identical rounded cards.** Equal boxes give every item equal weight. Use rows for comparison and give the main task more room.
- **A · B · C strings.** Repeated triplets make unrelated facts sound like taglines. Label the facts readers need to compare.
- **Monospace labels.** Use the text face for ordinary captions because monospace makes them resemble console output.
- **Arrows on every link.** Write a clear destination and save arrows for “Next” or “Back”, where direction matters.
- **One accented or italic headline word.** Styling picks the punchline. Let the wording carry the emphasis.
- **Decorative 01/02/03 labels.** Keep numbers for steps or a timeline because they imply an order.
- **Pill buttons.** Rounding every control makes actions resemble tags. Use the product's button shape.
- **Fade-up on every section.** Repeated entrances make readers wait for content. Show it immediately and reserve movement for changes, respecting `prefers-reduced-motion`.
- **Filler badges.** Drop a chip such as “Featured” when it draws attention without telling readers anything they can use.
- **Redundant headings.** Repeating the tab name adds an empty level. Name the group or drop the heading.
- **Nested cards.** Boxes inside boxes repeat the container at every level. Group child content with headings and spacing.
- **Fabricated trust.** Logo strips, testimonials, ratings and big numbers mimic evidence. Verify relationships, quotes and figures against supplied sources or remove the claim.
- **Sparkles on ordinary actions.** Label the action with its verb because the same wand could mean edit, sort or generate.
- **Tinted icon tiles.** Matching squares hide differences between features. Show the feature itself.
- **Emoji icons.** A rocket can stand in for almost any feature. Use an icon that identifies the action or use text alone.
- **Neon glow.** Use contrast to show state because a halo makes ordinary controls look permanently active.
- **Gradient text.** A colour sweep decorates any headline equally. Set the words in one legible colour.
- **Centred everything.** Align long text to a common edge so readers can find the start of each line.
- **Bento grids.** Tile sizes can reflect the grid more than the content. Size groups by what readers need to see together.
- **Glass panels.** Repeated blur suggests layers even on a flat page. Use a solid surface unless seeing behind it helps.
- **Mesh or blob backgrounds.** The same backdrop fits any hero. Show the product or leave the background plain.
- **Indigo gradient with Inter.** An untouched starter pairs them for any product. Choose type and colour from the brief.
- **Stock illustrations.** Generic scenes explain little about a tool. Show its actual screen.
- **Hype copy.** “Supercharge” could sell anything. Say what the visitor can do.

## Scanner rules

|Rule ID|Severity|What it matches|
|-|-|-|
|`shadcn-default-card`|high|Four of five Card classes, stock radius or neutral shadcn config with CSS variables|
|`ai-purple`|high|Listed purple-family utilities and hex colours|
|`gradient-text`|high|CSS or utility classes clipping a background to text|
|`purple-blue-gradient`|high|Purple-family utility stop pairs or linear gradients with listed purple hexes|
|`claude-default-look`|high|Two of cream background, listed serif, green or clay accent in one file|
|`accent-stripe`|high|Coloured side borders, rounded tops, inset shadows, pseudo-bars or Tailwind side utilities|
|`eyebrow-chrome`|medium|One named eyebrow or tracked uppercase label directly before a heading|
|`hero-three-cards`|medium|Tailwind one-column grid followed by three at medium width, optionally two at small|
|`rounded-everything`|medium|Large radius utilities or pill radius values|
|`fade-in-animations`|medium|Opacity entrances, in-view hooks, hover scaling or AOS attributes|
|`neon-glow`|medium|Zero-offset shadow patterns with neutral and inset exclusions|
|`emoji-as-icons`|medium|Listed emoji anywhere in scanned text|
|`tinted-icon-tiles`|medium|Three rounded tinted wrappers directly containing imported Lucide icons|
|`generic-font`|low|Inter, Geist or Roboto declarations or loaders|
|`headline-accent-word`|low|Emphasis tag or marked span inside h1 or h2|
|`middle-dot-meta`|low|Two distinct markup text runs with middle-dot triplets|
|`appended-arrow`|low|Three link or button labels ending in →|
|`hype-copy`|low|Stock phrases such as “Supercharge”|
|`stock-illustration`|low|unDraw, Storyset or DrawKit names|

## Known limits

Matches use source within one file. Dynamic classes, computed colours and unmarked labels can escape detection. Stripe checks recognise solid side borders from 2px, side colour declarations, rounded CSS tops from 3px, horizontal inset shadows from 2px and full-height pseudo-bars 2 to 8px wide. Neutral dividers and some quote, timeline and shape rules are skipped. Verify edges, hierarchy and text fit by eye.

## Sources

- [JCarterJohnson/vibecoded-design-tells (MIT)](https://github.com/JCarterJohnson/vibecoded-design-tells)
- [Anthropic frontend-design skill](https://raw.githubusercontent.com/anthropics/skills/main/skills/frontend-design/SKILL.md)
- [impeccable.style/slop](https://impeccable.style/slop/)
- [febbhav/signs-of-ai-design](https://github.com/febbhav/signs-of-ai-design)
- [Juuzoe/stop-design-slop](https://github.com/Juuzoe/stop-design-slop)
