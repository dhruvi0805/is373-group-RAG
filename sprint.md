# Sprint — Interactive code-grid background

## Phase 1 — Build and preview independently

- Build a reusable `<code-grid-background>` element with a quiet, evenly spaced dot grid.
- On pointer movement, replace dots inside a circle with randomized letters, digits, and code symbols. Keep the circle centered on the pointer, with the brightest and largest glyphs near its center.
- Reroll the glyphs several times per second, including while the pointer pauses. Fade back to dots when the pointer leaves.
- Keep the grid decorative so foreground content stays readable and interactive. Use a static grid for touch input and reduced-motion settings.
- Review the effect in the [standalone demo](app/static/code-grid/index.html). Check the center, edges, pointer exit, and a narrow viewport.

## Phase 2 — Integrate into the hero

- Remove the preview-only “code-background” label from the standalone demo.
- Mount the dot grid as the background of the home hero only. Clip the grid and its hover effect to the hero so the conversation area uses the app’s regular page background.
- Apply a vertical linear fade to the background layer. Keep the grid at full opacity at the top and fade its dots, glyphs, and glow into the current theme’s page background at the bottom edge. The fade applies to the background layer alone.
- Layer the welcome text, robot, suggested prompts, and composer above the background. Keep foreground content fully opaque, preserve link and button interactions, and let pointer movement over the hero drive the radial effect.

### Acceptance checks

- The standalone demo and hero show no “code-background” label.
- The grid and hover glyphs are fully visible near the top, progressively fade toward the bottom, and meet the page background without a visible seam in either theme.
- The grid is confined to the hero. The conversation and navigation remain readable when the chat scrolls into view.
- The robot, text, and controls remain clear in both themes. Typing, selecting a prompt, switching search modes, and sending a question work normally.
- Touch and reduced-motion settings show a static grid with the same bottom fade.

Phase 2 covers the hero integration. The standalone demo remains available for isolated review.
