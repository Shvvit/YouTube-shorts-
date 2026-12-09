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
                "facts": [
                    ("Its heart can stop during winter freezing.", "wood frog frozen winter snow forest"),
                    ("Ice forms in much of its body, while glucose helps protect its cells.", "wood frog close up amphibian leaf litter"),
                    ("When temperatures rise, it thaws and becomes active again.", "wood frog thawing spring pond"),
                ],
                "source_name": "US National Park Service",
                "url": "https://www.nps.gov/articles/000/wood-frog.htm",
            },
            {
                "title": "The tiny animal that survives extreme conditions",
                "hook": "This tiny animal can survive a vacuum",
                "facts": [
                    ("Tardigrades are microscopic animals found in water films and moss.", "tardigrade microscope moss water bear"),
                    ("In a dry state called tun, some can tolerate extreme conditions, including space vacuum.", "tardigrade cryptobiosis microscope close up"),
                    ("They are not indestructible: survival depends on species, conditions and exposure time.", "tardigrade microscope laboratory research"),
                ],
                "source_name": "European Space Agency",
                "url": "https://www.esa.int/Science_Exploration/Human_and_Robotic_Exploration/Research/Tardigrades_in_space",
            },
            {
                "title": "The shrimp with a shockwave punch",
                "hook": "This shrimp hunts with a shockwave",
                "facts": [
                    ("A pistol shrimp snaps a specialised claw shut at extraordinary speed.", "pistol shrimp snapping claw coral reef"),
                    ("The snap launches a fast water jet that creates a cavitation bubble.", "pistol shrimp underwater close up claw"),
                    ("When the bubble collapses, it produces a loud snap and a brief flash of light.", "pistol shrimp underwater reef macro"),
                ],
                "source_name": "Smithsonian Ocean",
                "url": "https://ocean.si.edu/ocean-life/invertebrates/pistol-shrimp",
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
                "facts": [
                    ("The Antikythera mechanism was recovered from an ancient shipwreck.", "Antikythera mechanism ancient Greek bronze gears museum"),
                    ("Its interlocking gears modelled astronomical cycles and predicted eclipses.", "Antikythera mechanism gears x ray reconstruction"),
                    ("Its complexity shows how sophisticated ancient Greek mechanical engineering could be.", "Antikythera mechanism museum reconstruction dial"),
                ],
                "source_name": "The British Museum",
                "url": "https://www.britishmuseum.org/collection/galleries/greek-roman-world",
            },
            {
                "title": "The loom that helped inspire computer programming",
                "hook": "A loom helped inspire modern computing",
                "facts": [
                    ("The Jacquard loom used punched cards to control woven patterns.", "Jacquard loom punched cards textile museum"),
                    ("The cards encoded instructions that could be changed without rebuilding the mechanism.", "Jacquard punched cards close up weaving"),
                    ("Charles Babbage and Ada Lovelace later drew on punched-card ideas in computing.", "Jacquard loom historical machine industrial museum"),
                ],
                "source_name": "Science Museum Group",
                "url": "https://www.sciencemuseum.org.uk/objects-and-stories",
            },
            {
                "title": "The first powered flight",
                "hook": "This 1903 machine changed the world",
                "facts": [
                    ("The Wright brothers' Flyer made its first powered flight in 1903.", "Wright Flyer 1903 Smithsonian aircraft"),
                    ("It was a controlled, sustained flight in a powered, heavier-than-air aircraft.", "Wright brothers first flight Kitty Hawk historical photo"),
                    ("That short flight helped launch the age of powered aviation.", "Wright Flyer museum aviation history"),
                ],
                "source_name": "Smithsonian National Air and Space Museum",
                "url": "https://airandspace.si.edu/explore/stories/first-flight",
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
                "facts": [
                    ("On a sufficiently hot surface, a water droplet can skate instead of spreading.", "Leidenfrost effect water droplet hot metal pan"),
                    ("A thin layer of vapour forms beneath the droplet and partly insulates it.", "Leidenfrost effect high speed water droplet vapor"),
                    ("This is called the Leidenfrost effect, named after Johann Leidenfrost.", "Leidenfrost effect science demonstration close up"),
                ],
                "source_name": "Encyclopaedia Britannica",
                "url": "https://www.britannica.com/science/Leidenfrost-effect",
            },
            {
                "title": "Why a spinning top refuses to fall",
                "hook": "Why does this spinning top stay upright?",
                "facts": [
                    ("A spinning top carries angular momentum.", "spinning top gyroscope physics experiment"),
                    ("External torque changes the direction of that angular momentum, producing precession.", "gyroscope precession physics demonstration"),
                    ("That is why a fast-spinning top can behave very differently from one at rest.", "spinning top slow motion close up"),
                ],
                "source_name": "OpenStax University Physics",
                "url": "https://openstax.org/books/university-physics-volume-1/pages/11-4-precession-of-a-gyroscope",
            },
            {
                "title": "The strange fluid that thickens when hit",
                "hook": "This liquid gets harder when you hit it",
                "facts": [
                    ("A mixture of cornstarch and water is a non-Newtonian fluid.", "oobleck cornstarch water non Newtonian fluid hand"),
                    ("Under a sudden force, its resistance to flow increases.", "oobleck non Newtonian fluid impact experiment"),
                    ("Move slowly and it flows; strike it quickly and it can feel solid.", "oobleck running on non Newtonian fluid demonstration"),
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
    scenes = [{
        "type": "hook",
        "text": story["hook"],
        "seconds": 3.4,
        "visual_subject": story["title"],
        "image_query": facts[0][1],
        "highlight": story["hook"].split()[-3:],
    }]
    narration = [story["hook"].rstrip(".!?") + "."]
    sources = []
    for index, (fact, image_query) in enumerate(facts, start=1):
        scenes.append({
            "type": "item",
            "rank": index,
            "title": story["title"] if index == 1 else f"Fact {index}",
            "text": fact,
            "seconds": 6.0,
            "visual_subject": fact,
            "image_query": image_query,
            "highlight": fact.split()[:3],
        })
        narration.append(fact)
    scenes.append({
        "type": "end",
        "text": outro,
        "seconds": 3.0,
        "visual_subject": story["title"],
        "reuse_hook_visual": True,
        "highlight": outro.split()[:2],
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
        "footer": f"Source: {topic['source_name']}",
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
