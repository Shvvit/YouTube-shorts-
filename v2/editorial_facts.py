"""Curated, source-backed editorial Shorts outside country rankings.

Facts are reviewed static records with explicit primary/authoritative source URLs.
AI is never allowed to invent or rewrite the factual claims.
"""
from __future__ import annotations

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
                "hook": "This frog can survive being frozen",
                "visual_anchor": "frog",
                "facts": [
                    ("Its heart can stop during winter freezing.", "wood frog Rana sylvatica full body in winter snow forest floor wildlife photograph"),
                    ("Ice forms inside; glucose helps protect its cells.", "wood frog Rana sylvatica full amphibian body close up forest leaf litter"),
                    ("It thaws as temperatures rise.", "wood frog Rana sylvatica full body beside spring pond thawing"),
                ],
                "source_name": "US National Park Service",
                "url": "https://www.nps.gov/kova/learn/nature/wood-frog.htm",
            },
            {
                "title": "The tiny animal that survives extreme conditions",
                "hook": "This tiny animal can survive a vacuum",
                "visual_anchor": "tardigrade",
                "facts": [
                    ("Tardigrades are microscopic animals found in moss.", "tardigrade microscope moss water bear"),
                    ("In a dry state, some tolerate extreme conditions, even space vacuum.", "tardigrade cryptobiosis microscope close up"),
                    ("They are not indestructible; survival depends on conditions.", "tardigrade microscope laboratory research"),
                ],
                "source_name": "European Space Agency",
                "url": "https://www.esa.int/media/tardigrade",
            },
            {
                "title": "The shrimp with a shockwave punch",
                "hook": "This shrimp hunts with a shockwave",
                "visual_anchor": "shrimp",
                "facts": [
                    ("A pistol shrimp snaps its specialised claw at high speed.", "pistol shrimp snapping claw coral reef"),
                    ("Its snap creates a fast jet and cavitation bubble.", "pistol shrimp underwater close up claw"),
                    ("The collapsing bubble makes a loud snap and brief flash.", "pistol shrimp underwater reef macro"),
                ],
                "source_name": "Smithsonian Ocean",
                "url": "https://www.nature.com/articles/35097152",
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
                "hook": "The ancient Greeks built this computer",
                "visual_anchor": "Antikythera",
                "facts": [
                    ("Divers found it in an ancient shipwreck.", "Antikythera mechanism complete bronze geared astronomical computer artifact museum"),
                    ("Its gears tracked stars and predicted eclipses.", "Antikythera mechanism bronze gears x ray reconstruction device"),
                    ("A remarkable feat of ancient engineering.", "Antikythera mechanism complete reconstructed ancient Greek astronomical computer dial"),
                ],
                "source_name": "The British Museum",
                "url": "https://www.asme.org/about-asme/engineering-history/landmarks/271-the-antikythera-mechanism",
            },
            {
                "title": "The loom that helped inspire computer programming",
                "hook": "A loom helped inspire modern computing",
                "visual_anchor": "Jacquard",
                "facts": [
                    ("The Jacquard loom used punched cards to control patterns.", "Jacquard loom punched cards textile museum"),
                    ("The cards stored instructions for different woven patterns.", "Jacquard punched cards close up weaving"),
                    ("Babbage later considered punched cards for his computing machines.", "Jacquard loom historical machine industrial museum"),
                ],
                "source_name": "Science Museum Group",
                "url": "https://www.si.edu/spotlight/punch-cards/punch-cards-before-tabulating-machines",
            },
            {
                "title": "The first powered flight",
                "hook": "This 1903 machine changed the world",
                "visual_anchor": "Wright Flyer",
                "facts": [
                    ("The Wright Flyer first flew under power in 1903.", "Wright Flyer 1903 Smithsonian aircraft"),
                    ("It completed controlled, sustained flight under engine power.", "Wright brothers first flight Kitty Hawk historical photo"),
                    ("That brief flight helped launch modern aviation.", "Wright Flyer museum aviation history"),
                ],
                "source_name": "Smithsonian National Air and Space Museum",
                "url": "https://airandspace.si.edu/collection-objects/1903-wrightflyer/nasm_A19610048000",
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
                "hook": "This water floats above a hot surface",
                "visual_anchor": "water droplet",
                "facts": [
                    ("On hot metal, water droplets can glide.", "Leidenfrost effect water droplet hot metal pan"),
                    ("A thin vapour layer forms beneath the droplet.", "Leidenfrost effect high speed water droplet vapor"),
                    ("This is the Leidenfrost effect.", "Leidenfrost effect science demonstration close up"),
                ],
                "source_name": "Encyclopaedia Britannica",
                "url": "https://www.nature.com/articles/nature11418",
            },
            {
                "title": "Why a spinning top refuses to fall",
                "hook": "Why does this spinning top stay upright?",
                "visual_anchor": "spinning top",
                "facts": [
                    ("A spinning top carries angular momentum.", "spinning top gyroscope physics experiment"),
                    ("External torque changes its direction, producing precession.", "gyroscope precession physics demonstration"),
                    ("A fast-spinning top behaves differently from one at rest.", "spinning top slow motion close up"),
                ],
                "source_name": "OpenStax University Physics",
                "url": "https://openstax.org/books/university-physics-volume-1/pages/11-4-precession-of-a-gyroscope",
            },
            {
                "title": "The strange fluid that thickens when hit",
                "hook": "This liquid gets harder when you hit it",
                "visual_anchor": "oobleck",
                "facts": [
                    ("Cornstarch and water make a strange fluid.", "oobleck cornstarch water non Newtonian fluid hand"),
                    ("Fast pressure makes the fluid resist movement.", "oobleck non Newtonian fluid impact experiment"),
                    ("It flows slowly, but stiffens when struck.", "oobleck running on non Newtonian fluid demonstration"),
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
    story = stories[(max(1, int(run_number)) - 1) % len(stories)]
    facts = story["facts"]
    # Allocate screen time per slide from its spoken-word load. Every scene
    # gets a visual-reading buffer; short scripts are paced to at least 30s.
    narration_lines = [story["hook"].rstrip(".!?") + "."]
    narration_lines.extend(fact for fact, _ in facts)
    narration_lines.append(outro.rstrip(".!?") + "!")
    scene_kinds = ["hook", "item", "item", "item", "end"]
    raw_durations = []
    for line, kind in zip(narration_lines, scene_kinds):
        words = len(line.split())
        buffer = {"hook": 2.4, "item": 2.8, "end": 2.0}[kind]
        raw_durations.append(buffer + words / 2.6)
    raw_total = sum(raw_durations)
    target_total = max(30.0, raw_total)
    duration_scale = target_total / raw_total
    scene_durations = [round(value * duration_scale, 2) for value in raw_durations]
    # Correct rounding drift on the final card so the timeline totals exactly.
    scene_durations[-1] = round(target_total - sum(scene_durations[:-1]), 2)
    scenes = [{
        "type": "hook",
        "text": story["hook"],
        "seconds": scene_durations[0],
        "visual_subject": story["title"],
        "visual_anchor": story.get("visual_anchor", ""),
        "image_query": facts[0][1],
    }]
    narration = [story["hook"].rstrip(".!?") + "."]
    sources = []
    for index, (fact, image_query) in enumerate(facts, start=1):
        scenes.append({
            "type": "item",
            "rank": index,
            "title": story["title"] if index == 1 else f"Fact {index}",
            "text": fact,
            "seconds": scene_durations[index],
            "visual_subject": fact,
            "visual_anchor": story.get("visual_anchor", ""),
            "image_query": image_query,
        })
        narration.append(fact)
    scenes.append({
        "type": "end",
        "text": outro,
        "seconds": scene_durations[-1],
        "visual_subject": story["title"],
        "reuse_hook_visual": True,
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
        "facts": [{"claim": fact, "image_query": query} for fact, query in facts],
        "trend_basis": "Google Trends is a weak signal only; factual narration is curated and sourced, never generated by AI.",
        "trend_feed_available": bool(trends.get("trend_feed_available")),
        "trend_candidates_used": trends.get("trends", [])[:12],
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "review_status": "DRAFT — check source page and visual attribution before publication",
    }
    return short, research, " ".join(narration)
