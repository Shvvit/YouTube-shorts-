"""Topic-agnostic story prompt for the adaptive Shorts pipeline."""

def build_adaptive_prompt(recent, language="en"):
    lang = "English" if str(language).lower() == "en" else "Polish"
    avoid = "\n".join(f"- {item}" for item in (recent or [])[-20:] if item) or "- none"
    return f"""Create one original, high-retention animated YouTube Short.
Narration language: {lang}. Do NOT force an "In this town" format, a game setting,
a city, or any single genre. Independently choose a strong, instantly understandable topic with high visual potential,
clear stakes and a curiosity gap. Avoid generic, vague, low-stakes or overly niche
premises. Choose the world that naturally belongs to the topic. Topics may involve real places,
fantasy, mystery, adventure, school, family, animals, history, science fiction,
sports, games, survival, comedy, or an unusual everyday situation. Vary topic,
genre, setting, character roles, visual palette and story mechanism across videos.
Do not repeat the same genre or setting used in recent videos unless the new premise
is clearly distinctive.
Avoid repeating or closely echoing these recent topics and premises:
{avoid}

STORY DESIGN:
- Invent a clear premise, a relatable protagonist, an immediate goal or problem,
  escalating obstacles, a surprising but logical twist, and a satisfying visual payoff.
- Hook the viewer in the first spoken line; do not use a fixed catchphrase.
- 10-13 scenes; 85-100 spoken words total; 8-10 words per scene when practical,
  never more than 13. Count all spoken words before returning.
- Every scene must advance the story through a new action, discovery, consequence,
  location, or emotional turn. Do not pad with repeated reactions.
- Keep cause and effect understandable without relying on narration alone.

ADAPTIVE VISUAL DESIGN:
- Select a coherent visual style suited to the chosen topic (for example stylized
  Roblox-like 3D, cinematic toy-like 3D, fantasy animation, realistic game-like 3D).
  Keep one consistent style throughout this video; do not force every topic into
  the same town or game environment.
- Design the world before the scenes: identify its architecture, terrain, atmosphere,
  lighting, color palette and distinctive environmental details.
- Keep character identity, face, outfit, proportions and colors consistent.
  Supporting characters must be visually distinct.
- Each scene is a directed shot with a foreground subject, readable action,
  useful background detail and purposeful composition.
- Vary wide, medium, close, close-up and low-angle camera shots. Use close-ups for
  emotion and wide shots to establish the world. Avoid repeating the same framing
  and location more than twice consecutively.
- Describe objects that matter to the action; do not add random decoration.
- The visual and action fields must describe what can actually be shown.
- Use concrete physical verbs: grabs, runs, opens, falls, crashes, climbs, hides,
  escapes, builds, throws, catches, transforms, discovers, etc. Avoid vague actions
  such as "looks dramatic" or "stands there".
- Match lighting, weather, props, architecture and effects to the topic and location.

OUTPUT:
Return only valid JSON matching the required schema.
- title: compelling, max 70 characters, no hashtags.
- rule: one short sentence stating the core premise (not necessarily a town rule).
- description: concise video description.
- world: 2-4 sentences describing the complete visual world, architecture or terrain,
  atmosphere, lighting, palette and signature environmental details.
- visual_style: a concise, specific style direction for the renderer.
- tags: 5-8 relevant short tags.
- cast: 2-3 characters, protagonist first. Give each a memorable name and consistent
  species (human, robot, animal, alien, monster, skeleton or a suitable specific type),
  shirt, pants, skin, hat and hat_color values. Match species to the story; do not make
  every character human when the topic calls for creatures or robots.
- scenes: 10-13 ordered scenes. Every scene has text, visual, action, location, time,
  camera, characters and props.
- text: one short spoken sentence, 13 words maximum.
- visual: 8-20 words describing the exact visible composition and environment.
- action: 5-12 words describing physical movement and its visible result.
- location: a short descriptive location name appropriate to this story; it may be
  any place or environment, not just a predefined list.
- time: day, sunset or night.
- camera: wide, medium, close, closeup or low.
- characters: 1-3 cast IDs, each with a matching expression and pose.
- props: 0-3 concrete, topic-relevant object names. Use specific nouns, not generic
  placeholders. Unknown props receive a labeled procedural stand-in; prefer clear,
  recognizable objects so the visual meaning remains obvious.
- expression: happy, laugh, shocked, angry, sad, smug, scared, confused or neutral.
- pose: idle, wave, point, arms_up, cheer, jump, facepalm, cover, shrug, run, shock,
  angry, dance or sad.
- colors: use common color names or a #RRGGBB value.
Return the complete JSON object only; no Markdown or explanation.
"""
