"""Curated, source-backed editorial Shorts outside country rankings.

Facts are reviewed static records with explicit primary/authoritative source URLs.
AI is never allowed to invent or rewrite the factual claims.
"""
from __future__ import annotations

import os

from datetime import datetime, timezone

EDITORIAL_TOPICS = {
    "animal_survival": {
        "category": "animals_nature",
        "format": "animal_fact_story",
        "visual_profile": "nature_explainer",
        "title": "Animals with unbelievable survival abilities",
        "source_name": "Curated zoology sources",
        "reason": "A curated set of zoology facts with source links; no generated claims.",
        "stories": [
            {
                "title": "The frog that freezes solid",
                "fact_titles": ["WINTER FREEZE", "CELL PROTECTION", "SPRING THAW"],
                "hook": "This frog survives freezing",
                "hook_image_query": "adult wood frog Rana sylvatica full body winter forest macro",
                "visual_anchor": "Rana sylvatica",
                "narration_facts": ["Each winter, this frog can freeze almost solid.","Glucose builds up in its tissues and protects cells.","When temperatures rise, its body thaws and restarts."],
                "facts": [
                    ("Freezes through winter", "adult wood frog Rana sylvatica frozen winter snow wildlife photograph"),
                    ("Glucose protects cells", "wood frog Rana sylvatica close up winter wildlife photograph"),
                    ("Thaws in spring", "wood frog Rana sylvatica emerging from winter thaw spring pond"),
                ],
                "source_name": "US National Park Service",
                "url": "https://www.nps.gov/kova/learn/nature/wood-frog.htm",
            },
            {
                "title": "The tiny animal that survives extreme conditions",
                "fact_titles": ["MOSS-DWELLING ANIMAL", "SLEEPING STATE", "NOT INVINCIBLE"],
                "hook": "This tiny animal survived space vacuum",
                "hook_image_query": "tardigrade scanning electron microscope water bear micrograph",
                "visual_anchor": "tardigrade",
                "narration_facts": ["Some tardigrades survived the vacuum of outer space.","Others endured exposure to unfiltered solar radiation.","After rehydration, surviving animals became active again."],
                "facts": [
                    ("Survives space vacuum", "tardigrade water bear scanning electron microscope micrograph"),
                    ("Withstands solar radiation", "tardigrade space experiment solar radiation exposure microscope research"),
                    ("Reactivates after rehydration", "tardigrade water bear rehydration active microscope close up"),
                ],
                "source_name": "Current Biology research study",
                "url": "https://www.sciencedirect.com/science/article/pii/S0960982208008051",
            },
            {
                "title": "The shrimp with a shockwave punch",
                "fact_titles": ["THE SNAP", "BUBBLE SHOCKWAVE", "SONIC COLLAPSE"],
                "hook": "This shrimp hunts with shockwaves",
                "hook_image_query": "pistol shrimp Alpheus underwater close up coral reef",
                "visual_anchor": "pistol shrimp",
                "narration_facts": ["The shrimp snaps its oversized claw with force.","A fast water jet creates a cavitation bubble.","When the bubble collapses, it can stun prey."],
                "facts": [
                    ("Claw fires a jet", "Alpheus snapping shrimp oversized claw close up underwater"),
                    ("Cavitation bubble forms", "snapping shrimp cavitation bubble high speed research image"),
                    ("Bubble stuns nearby prey", "pistol shrimp underwater prey coral reef macro"),
                ],
                "source_name": "Science research study",
                "url": "https://pubmed.ncbi.nlm.nih.gov/11000111/",
            },
        ],
    },
    "forgotten_inventions": {
        "category": "history_technology",
        "format": "historical_technology_story",
        "visual_profile": "cinematic_history",
        "title": "Inventions that were centuries ahead of their time",
        "source_name": "Museum and research-institution sources",
        "reason": "Historical technology stories based on museum and research-institution sources.",
        "stories": [
            {
                "title": "The ancient Greek machine that modelled the sky",
                "fact_titles": ["SHIPWRECK DISCOVERY", "GEARS OF THE SKY", "ANCIENT PREDICTIONS"],
                "hook": "Greeks built an ancient computer",
                "hook_image_query": "Antikythera mechanism full reconstruction museum display",
                "visual_anchor": "Antikythera mechanism",
                "narration_facts": ["Divers recovered the mechanism from an ancient shipwreck.","Interlocking gears modelled lunar and solar cycles.","It could predict eclipses using mechanical calculations."],
                "facts": [
                    ("Found in shipwreck", "Antikythera shipwreck sponge divers underwater archaeology historical photograph"),
                    ("Gears modelled the sky", "Antikythera mechanism gears x ray tomography internal gear train reconstruction"),
                    ("Predicted solar eclipses", "Antikythera mechanism astronomical calendar front dial planetary cycles reconstruction"),
                ],
                "source_name": "American Society of Mechanical Engineers (ASME)",
                "url": "https://www.asme.org/about-asme/engineering-history/landmarks/271-the-antikythera-mechanism",
            },
            {
                "id": "jacquard_computing",
                "title": "The loom that helped inspire computer programming",
                "fact_titles": ["HOLES AS INSTRUCTIONS", "ONE CARD, ONE ROW", "A COMPUTER BEFORE COMPUTERS"],
                "hook": "A loom helped inspire the computer",
                "hook_image_query": "Jacquard loom antique textile weaving machine full view",
                "visual_anchor": "Jacquard",
                "narration_facts": ["Each punched card selected threads in the loom.","One card encoded a single row of fabric.","Babbage later proposed cards for his Analytical Engine."],
                "facts": [
                    ("Holes in cards lifted selected threads.", "Jacquard punched cards close up loom thread selection"),
                    ("One card set the pattern for one row.", "Jacquard woven silk pattern punched cards textile close up"),
                    ("Babbage proposed cards for his Analytical Engine.", "Charles Babbage Analytical Engine punched cards museum"),
                ],
                "source_name": "Smithsonian National Museum of American History",
                "url": "https://www.si.edu/spotlight/punch-cards/punch-cards-before-tabulating-machines",
            },
            {
                "title": "The first powered flight",
                "fact_titles": ["FIRST FLIGHT", "CONTROLLED POWER", "AVIATION BEGINS"],
                "hook": "This 1903 machine changed flight",
                "hook_image_query": "Wright brothers 1903 first flight Kitty Hawk historical photograph",
                "visual_anchor": "Wright Flyer",
                "narration_facts": ["On December 17, 1903, the Flyer made history.","Orville Wright's first flight lasted just twelve seconds.","Its controls helped make powered flight repeatable."],
                "facts": [
                    ("First powered flight", "Wright Flyer 1903 Orville Wright first powered flight Kitty Hawk historical photograph"),
                    ("Twelve seconds airborne", "Wright Flyer first flight twelve seconds Kitty Hawk archival photograph"),
                    ("Controlled flight", "Wright brothers Wright Flyer three axis control system wing warping elevator rudder museum"),
                ],
                "source_name": "Smithsonian National Air and Space Museum",
                "url": "https://airandspace.si.edu/collection-objects/1903-wrightflyer/nasm_A19610048000",
            },
            {
                "title": "Why airplane windows are rounded",
                "fact_titles": ["SQUARE WINDOWS", "HIDDEN STRESS", "ROUNDED REDESIGN"],
                "hook": "Airplane windows were not always rounded",
                "hook_image_query": "modern airplane oval passenger window cabin close up",
                "visual_anchor": "aircraft passenger windows",
                "narration_facts": ["Early Comet aircraft had square passenger windows.","Repeated cabin pressure stressed their sharp corners.","Rounded designs reduced dangerous stress concentrations."],
                "facts": [
                    ("Square passenger windows", "de Havilland Comet 1 square passenger windows historic aircraft exterior"),
                    ("Stress at sharp corners", "de Havilland Comet fuselage pressure tank fatigue test square window corner"),
                    ("Rounded redesign", "modern aircraft oval passenger window rounded corner close up"),
                ],
                "source_name": "Smithsonian National Air and Space Museum",
                "url": "https://howthingsfly.si.edu/ask-an-explainer/why-are-pressurized-windows-rounded-corners",
            },
        ],
    },
    "counterintuitive_physics": {
        "category": "science_space",
        "format": "physics_explainer",
        "visual_profile": "scientific_diagram",
        "title": "Physics that looks impossible",
        "source_name": "University and science reference sources",
        "reason": "Short visual explanations of established physical effects, with authoritative source links.",
        "stories": [
            {
                "title": "The water that refuses to touch a hot pan",
                "fact_titles": ["DANCING DROPLETS", "VAPOUR CUSHION", "LEIDENFROST EFFECT"],
                "hook": "Water floats above hot metal",
                "hook_image_query": "Leidenfrost effect water droplet hot metal pan close up",
                "visual_anchor": "water droplet",
                "narration_facts": ["Water droplets can skate across extremely hot metal.","A thin vapor layer forms beneath each droplet.","That vapor cushion slows heat transfer dramatically."],
                "facts": [
                    ("Water skates on hot metal", "Leidenfrost effect water droplet hot metal pan experiment"),
                    ("A hidden vapour cushion", "Leidenfrost effect high speed water droplet vapor hot plate"),
                    ("Heat transfer slows", "Leidenfrost effect science demonstration close up hot surface"),
                ],
                "source_name": "Encyclopaedia Britannica",
                "url": "https://www.nature.com/articles/nature11418",
            },
            {
                "title": "Why a spinning top refuses to fall",
                "fact_titles": ["ANGULAR MOMENTUM", "PRECESSION", "SPIN STABILITY"],
                "hook": "This top resists falling",
                "hook_image_query": "spinning top toy rotating on table macro photograph",
                "visual_anchor": "spinning top",
                "narration_facts": ["A spinning top stores angular momentum as it rotates.","External torque redirects its axis, causing precession.","That motion helps the top remain upright."],
                "facts": [
                    ("Angular momentum", "spinning top toy rotating on table macro photography"),
                    ("Precession redirects the axis", "gyroscope in hand precession demonstration photograph"),
                    ("Resists falling", "spinning top balancing on point high speed photograph"),
                ],
                "source_name": "OpenStax University Physics",
                "url": "https://openstax.org/books/university-physics-volume-1/pages/11-4-precession-of-a-gyroscope",
            },
            {
                "title": "The strange fluid that thickens when hit",
                "fact_titles": ["MIX THE FLUID", "PRESSURE RESPONSE", "IMPACT STIFFENING"],
                "hook": "This liquid hardens when struck",
                "hook_image_query": "oobleck non Newtonian fluid hands experiment",
                "visual_anchor": "oobleck",
                "narration_facts": ["Mix cornstarch and water to create oobleck.","Under sudden stress, its particles jam together.","The mixture stiffens and resists a fast impact."],
                "facts": [
                    ("Mix cornstarch and water", "oobleck cornstarch water non Newtonian fluid hand experiment"),
                    ("Particles jam under pressure", "oobleck non Newtonian fluid impact experiment close up"),
                    ("Stiffens on impact", "oobleck running on non Newtonian fluid demonstration"),
                ],
                "source_name": "University of Illinois Physics",
                "url": "https://van.physics.illinois.edu/ask/listing/1130",
            },
        ],
    },
}


def build_editorial_output(topic_id: str, run_number: int, outro: str, trends: dict):
    """Build a 3-fact, source-linked story. Facts remain curated and immutable."""
    if topic_id not in EDITORIAL_TOPICS:
        raise ValueError(f"Unknown editorial topic: {topic_id}")
    topic = EDITORIAL_TOPICS[topic_id]
    stories = topic["stories"]
    story_override = os.getenv("EDITORIAL_STORY_OVERRIDE", "").strip()
    if story_override:
        story = next(
            (item for item in stories if item.get("id") == story_override or item.get("title") == story_override),
            None,
        )
        if story is None:
            raise ValueError(f"Unknown editorial story override: {story_override}")
    else:
        story = stories[(max(1, int(run_number)) - 1) % len(stories)]
    facts = story["facts"]
    # Match each card to spoken-word time instead of stretching every story
    # to an arbitrary 20-second minimum. The hook includes its explicit 0.5s pause.
    # Estimate spoken duration from characters (Kokoro pacing varies with word length),
    # then add a small reading hold per card and the explicit half-second hook pause.
    narration_lines = [story["hook"].rstrip(".!?") + "."]
    spoken_facts = story.get('narration_facts', [fact for fact, _ in facts])
    if len(spoken_facts) != len(facts):
        raise ValueError('Each story must have one narration line per fact.')
    narration_lines.extend(spoken_facts)
    narration_lines.append(outro.rstrip(".!?") + "!")
    scene_kinds = ["hook", "item", "item", "item", "end"]
    raw_durations = []
    for line, kind in zip(narration_lines, scene_kinds):
        words = len(line.split())
        buffer = 0.15
        pause = 0.5 if kind == "hook" else 0.0
        raw_durations.append(buffer + pause + len(line) / 13.9)
    target_total = sum(raw_durations)
    scene_durations = [round(value, 2) for value in raw_durations]
    # Correct rounding drift so scene boundaries and the total duration agree.
    scene_durations[-1] = round(target_total - sum(scene_durations[:-1]), 2)
    scenes = [{
        "type": "hook",
        "text": story["hook"],
        "seconds": scene_durations[0],
        "visual_subject": story["title"],
        "visual_anchor": story.get("visual_anchor", ""),
        "image_query": story.get("hook_image_query", facts[0][1]),
    }]
    # A short deliberate beat separates the hook from the first factual reveal.
    narration = [story["hook"].rstrip(".!?") + ". [PAUSE:500]"]
    sources = []
    for index, (fact, image_query) in enumerate(facts, start=1):
        scenes.append({
            "type": "item",
            "rank": index,
            "title": story.get("fact_titles", [])[index - 1] if story.get("fact_titles") else story["title"],
            "text": fact,
            "seconds": scene_durations[index],
            "visual_subject": fact,
            "visual_anchor": story.get("visual_anchor", ""),
            "visual_variant": index,
            "image_query": image_query,
        })
        narration.append(spoken_facts[index - 1])
    scenes.append({
        "type": "end",
        "text": outro,
        "seconds": scene_durations[-1],
        "visual_subject": story["title"],
    })
    narration.append(outro.rstrip(".!?") + "!")
    sources.append({
        "rank": 1,
        "claim": story["title"] + " — three factual points",
        "source_name": topic["source_name"],
        "url": story["url"],
    })
    short = {
        "theme": "volt",
        "category": topic["category"],
        "format": topic["format"],
        "visualProfile": topic["visual_profile"],
        "font": "Poppins",
        "progress": True,
        "handle": "@Shvvit",
        "footer": "Sources linked in description",
        "highlightStyle": "box",
        "sfx": True,
        "scenes": scenes,
    }
    research = {
        "topic": story["title"],
        "category": topic["category"],
        "format": topic["format"],
        "visual_profile": topic["visual_profile"],
        "reason": topic["reason"],
        "source_name": topic["source_name"],
        "sources": sources,
        "facts": [{"claim": spoken_facts[index], "caption": fact, "image_query": query} for index, (fact, query) in enumerate(facts)],
        "trend_basis": "Google Trends is a weak signal only; factual narration is curated and sourced, never generated by AI.",
        "trend_feed_available": bool(trends.get("trend_feed_available")),
        "trend_candidates_used": trends.get("trends", [])[:12],
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "review_status": "DRAFT — check source page and visual attribution before publication",
    }
    return short, research, " ".join(narration)
