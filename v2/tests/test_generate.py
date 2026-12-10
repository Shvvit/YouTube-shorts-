import unittest

from generate import (
    FALLBACK_TOPIC,
    TOPICS,
    TOPIC_POPULARITY_WEIGHTS,
    build_output,
    format_value,
    country_name_map,
    is_allowed_source,
    rank_records,
    rank_earthquakes,
    build_earthquake_output,
    apod_caption_excerpt,
    build_nasa_apod_output,
    select_topic_for_run,
    resolve_topic_for_run,
)


class DataFirstTests(unittest.TestCase):
    def setUp(self):
        self.countries = {
            "RUS": "Russia",
            "CAN": "Canada",
            "USA": "United States",
            "CHN": "China",
            "BRA": "Brazil",
        }

    def test_ranking_is_sorted_from_real_numeric_values(self):
        rows = [
            {"countryiso3code": "USA", "value": 9_833_517, "date": "2024"},
            {"countryiso3code": "RUS", "value": 17_098_242, "date": "2024"},
            {"countryiso3code": "BRA", "value": 8_515_767, "date": "2024"},
            {"countryiso3code": "CAN", "value": 9_984_670, "date": "2024"},
            {"countryiso3code": "CHN", "value": 9_596_961, "date": "2024"},
            {"countryiso3code": "AAA", "value": 40_000_000, "date": "2024"},
            {"countryiso3code": "MEX", "value": None, "date": "2024"},
        ]
        ranked = rank_records(rows, self.countries)
        self.assertEqual(
            [x["country"] for x in ranked],
            ["Russia", "Canada", "United States", "China", "Brazil"],
        )

    def test_aggregate_and_missing_values_are_excluded(self):
        rows = [
            {"countryiso3code": "AAA", "value": 99_000_000, "date": "2024"},
            {"countryiso3code": "RUS", "value": 17_000_000, "date": "2024"},
        ]
        with self.assertRaisesRegex(RuntimeError, "valid country records"):
            rank_records(rows, self.countries)

    def test_value_formatting(self):
        self.assertEqual(format_value(17_098_242, "area"), "17.1 million km²")
        self.assertEqual(format_value(1_400_000_000, "population"), "1.4 billion people")
        self.assertTrue(format_value(30_000_000_000_000, "gdp").startswith("USD 30 trillion"))

    def test_build_output_keeps_ai_away_from_ranking_order(self):
        ranked = [
            {"iso3": "RUS", "country": "Russia", "value": 17_098_242, "year": "2024"},
            {"iso3": "CAN", "country": "Canada", "value": 9_984_670, "year": "2024"},
            {"iso3": "USA", "country": "United States", "value": 9_833_517, "year": "2024"},
            {"iso3": "CHN", "country": "China", "value": 9_596_961, "year": "2024"},
            {"iso3": "BRA", "country": "Brazil", "value": 8_515_767, "year": "2024"},
        ]
        trends = {"trend_feed_available": True, "trends": []}
        short, research, narration = build_output(
            "surface_area", "The world's five biggest countries",
            "Which one surprised you?", ranked, "2024", trends
        )
        items = [s for s in short["scenes"] if s["type"] == "item"]
        self.assertEqual([s["rank"] for s in items], [5, 4, 3, 2, 1])
        self.assertEqual(
            [s["title"] for s in items],
            ["Brazil", "China", "United States", "Canada", "Russia"],
        )
        self.assertEqual([s["rank"] for s in research["sources"]], [1, 2, 3, 4, 5])
        self.assertIn("At number five, Brazil", narration)
        self.assertIn("winner is... [PAUSE:500] Russia", narration)
        self.assertGreater(next(s for s in items if s["rank"] == 1)["seconds"], next(s for s in items if s["rank"] == 2)["seconds"])
        self.assertIn("Russia is", short["scenes"][0]["text"])
        self.assertTrue(all("comparison" in s for s in items))
        self.assertIn("SHARE OF #1", items[0]["comparison"]["label"])
        self.assertTrue(all(s.get("image_query") or s.get("reuse_hook_visual") for s in short["scenes"]))
        brazil_scene = next(s for s in items if s["title"] == "Brazil")
        self.assertIn("Amazon rainforest", brazil_scene["image_query"])
        self.assertIn("visual_subject", brazil_scene)
        gdp_ranked = [
            {**r, "country": country, "value": value}
            for r, country, value in zip(
                ranked,
                ["United States", "China", "Germany", "Japan", "India"],
                [29.3e12, 18.7e12, 4.69e12, 4.19e12, 3.76e12],
            )
        ]
        gdp_short, _, gdp_narration = build_output(
            "gdp", "old hook", "Follow for more.", gdp_ranked, "2024", trends
        )
        self.assertIn("Mumbai skyline", gdp_short["scenes"][1]["image_query"])
        self.assertIn("beats the next two combined", gdp_short["scenes"][0]["text"])
        self.assertIn("China and Germany combined.", gdp_narration)
        self.assertTrue(all(s["seconds"] >= 4.8 for s in items))
        self.assertGreaterEqual(sum(s["seconds"] for s in short["scenes"]), 30.0)
        self.assertLessEqual(len(narration.split()), 55)
        self.assertEqual(short["category"], "geography")
        self.assertEqual(short["format"], "top_five_ranking")
        self.assertEqual(short["visualProfile"], "geography_ranking")
        self.assertEqual(research["category"], "geography")

    def test_only_world_bank_sources_are_allowed(self):
        self.assertTrue(is_allowed_source("https://api.worldbank.org/v2/country/RUS/indicator/AG.SRF.TOTL.K2"))
        self.assertFalse(is_allowed_source("https://random-blog.example/fact"))
        self.assertFalse(is_allowed_source("http://api.worldbank.org/v2/country/RUS"))

    def test_country_metadata_excludes_aggregate_regions(self):
        rows = [
            {"id": "USA", "name": "United States", "region": {"id": "NAC"}},
            {"id": "WLD", "name": "World", "region": {"id": "NA"}},
        ]
        self.assertEqual(country_name_map(rows), {"USA": "United States"})

    def test_fallback_topic_exists(self):
        self.assertIn(FALLBACK_TOPIC, TOPICS)

    def test_explicit_topic_override_is_validated_and_precedes_rotation(self):
        self.assertEqual(resolve_topic_for_run(146, 1, "animal_survival"), "animal_survival")
        with self.assertRaisesRegex(ValueError, "Unknown or disabled"):
            resolve_topic_for_run(146, 1, "not_a_topic")
        with self.assertRaisesRegex(ValueError, "Unknown or disabled"):
            resolve_topic_for_run(146, 1, "urban_population")

    def test_topic_rotation_uses_popularity_weights_without_dropping_topics(self):
        enabled = {key for key, topic in TOPICS.items() if topic.get("enabled", True)}
        cycle_length = sum(
            TOPIC_POPULARITY_WEIGHTS.get(key, 1)
            for key, topic in TOPICS.items() if topic.get("enabled", True)
        )
        selected = [select_topic_for_run(40 + offset, 1) for offset in range(cycle_length)]
        next_topic = select_topic_for_run(40 + cycle_length, 1)
        self.assertEqual(set(selected), enabled)
        self.assertGreater(selected.count("counterintuitive_physics"), selected.count("population"))
        self.assertGreater(selected.count("animal_survival"), selected.count("population"))
        self.assertEqual(next_topic, selected[0])

    def test_live_trend_match_prioritizes_relevant_topic(self):
        self.assertEqual(
            select_topic_for_run(1, 1, ["NASA space telescope discovery"]),
            "nasa_apod",
        )
        self.assertEqual(
            select_topic_for_run(1, 1, ["A strange physics experiment"]),
            "counterintuitive_physics",
        )

    def test_new_topics_have_supported_units_and_source_metadata(self):
        required = {"life_expectancy", "co2_per_capita", "internet_users", "renewable_energy",
                    "forest_area", "urban_population", "population_density", "unemployment",
                    "child_mortality", "electricity_access", "air_pollution", "exports"}
        self.assertTrue(required.issubset(TOPICS))
        for topic_id in required:
            topic = TOPICS[topic_id]
            self.assertTrue(topic["indicator"])
            self.assertTrue(topic["source_name"])
            self.assertTrue(topic["image_query"])
            self.assertIn(topic["unit"], {"years", "co2", "percent", "density", "mortality", "pm25", "usd"})

    def test_new_topic_output_formats_units_and_uses_relevant_visuals(self):
        ranked = [
            {"iso3": "RUS", "country": "Russia", "value": 82.4, "year": "2023"},
            {"iso3": "CAN", "country": "Canada", "value": 81.7, "year": "2023"},
            {"iso3": "USA", "country": "United States", "value": 78.9, "year": "2023"},
            {"iso3": "CHN", "country": "China", "value": 77.3, "year": "2023"},
            {"iso3": "BRA", "country": "Brazil", "value": 75.1, "year": "2023"},
        ]
        trends = {"trend_feed_available": True, "trends": []}
        short, research, narration = build_output(
            "life_expectancy", "old hook", "Follow for more.", ranked, "2023", trends
        )
        self.assertEqual(short["category"], "human_body")
        self.assertEqual(short["scenes"][1]["text"], "75.1 years")
        brazil_scene = next(s for s in short["scenes"] if s.get("title") == "Brazil")
        self.assertIn("Brazil scenic landscape", brazil_scene["image_query"])
        self.assertIn("Russia scenic landscape", short["scenes"][0]["image_query"])
        longevity_ranked = [
            {"iso3": "MCO", "country": "Monaco", "value": 86.4, "year": "2023"},
            {"iso3": "SMR", "country": "San Marino", "value": 85.7, "year": "2023"},
            {"iso3": "HKG", "country": "Hong Kong SAR, China", "value": 85.2, "year": "2023"},
            {"iso3": "LIE", "country": "Liechtenstein", "value": 84.6, "year": "2023"},
            {"iso3": "CHE", "country": "Switzerland", "value": 84.2, "year": "2023"},
        ]
        longevity_short, _, _ = build_output(
            "life_expectancy", "old hook", "Follow for more.",
            longevity_ranked, "2023", trends
        )
        monaco_scene = next(s for s in longevity_short["scenes"] if s.get("title") == "Monaco")
        self.assertIn("Monaco Monte Carlo harbor coastline", monaco_scene["image_query"])
        self.assertEqual(longevity_short["scenes"][0]["image_query"], "Monaco Monte Carlo harbor coastline aerial")
        self.assertIn("75.1 years", narration)
        self.assertEqual(research["sources"][0]["year"], "2023")

    def test_tied_values_share_rank_and_narration_never_invents_a_single_winner(self):
        ranked = [
            {"iso3": "BHR", "country": "Bahrain", "value": 100.0, "year": "2023"},
            {"iso3": "SAU", "country": "Saudi Arabia", "value": 100.0, "year": "2023"},
            {"iso3": "ARE", "country": "United Arab Emirates", "value": 100.0, "year": "2023"},
            {"iso3": "KWT", "country": "Kuwait", "value": 99.7, "year": "2023"},
            {"iso3": "LUX", "country": "Luxembourg", "value": 99.3, "year": "2023"},
        ]
        short, _, narration = build_output(
            "internet_users", "old hook", "Follow for more.", ranked, "2023",
            {"trend_feed_available": True, "trends": []}
        )
        items = [scene for scene in short["scenes"] if scene["type"] == "item"]
        self.assertEqual([scene["rank"] for scene in items], [5, 4, 1, 1, 1])
        self.assertIn("Bahrain is tied for first place", narration)
        self.assertIn("Saudi Arabia is tied for first place", narration)
        self.assertIn("United Arab Emirates is tied for first place", narration)
        self.assertNotIn("winner is Bahrain", narration)
        self.assertNotIn("Second is Saudi Arabia", narration)

    def test_export_rankings_use_country_matched_ports(self):
        ranked = [
            {"iso3":"CHN","country":"China","value":3.54e12,"year":"2023"},
            {"iso3":"USA","country":"United States","value":3.07e12,"year":"2023"},
            {"iso3":"DEU","country":"Germany","value":1.96e12,"year":"2023"},
            {"iso3":"GBR","country":"United Kingdom","value":1.09e12,"year":"2023"},
            {"iso3":"FRA","country":"France","value":1.05e12,"year":"2023"},
        ]
        short, _, _ = build_output(
            "exports", "old hook", "Follow for more.", ranked, "2023",
            {"trend_feed_available":True,"trends":[]}
        )
        items = [s for s in short["scenes"] if s["type"] == "item"]
        anchors = {s["title"]: s["visual_anchor"] for s in items}
        self.assertEqual(anchors["China"], "Shanghai")
        self.assertEqual(anchors["Germany"], "Hamburg")
        self.assertEqual(anchors["France"], "Marseille")
        self.assertEqual(anchors["United Kingdom"], "Felixstowe")
        self.assertEqual(anchors["United States"], "Los Angeles")
        self.assertIn("Shanghai China container port", next(s for s in items if s["title"] == "China")["image_query"])

    def test_population_density_uses_country_specific_city_visuals(self):
        ranked = [
            {"iso3": "MAC", "country": "Macao SAR, China", "value": 21000.0, "year": "2023"},
            {"iso3": "MCO", "country": "Monaco", "value": 18000.0, "year": "2023"},
            {"iso3": "SGP", "country": "Singapore", "value": 8000.0, "year": "2023"},
            {"iso3": "HKG", "country": "Hong Kong SAR, China", "value": 7000.0, "year": "2023"},
            {"iso3": "GIB", "country": "Gibraltar", "value": 5000.0, "year": "2023"},
        ]
        short, _, _ = build_output(
            "population_density", "old hook", "Follow for more.", ranked, "2023",
            {"trend_feed_available": True, "trends": []}
        )
        self.assertIn("Macau Cotai skyline", short["scenes"][0]["image_query"])
        self.assertEqual(short["scenes"][0]["visual_anchor"], "Macau")
        singapore = next(s for s in short["scenes"] if s.get("title") == "Singapore")
        self.assertIn("Singapore Marina Bay skyline", singapore["image_query"])
        self.assertEqual(singapore["visual_anchor"], "Singapore")

    def test_ascending_topic_ranking_selects_lowest_values(self):
        rows = [
            {"countryiso3code": "USA", "value": 99, "date": "2023"},
            {"countryiso3code": "RUS", "value": 10, "date": "2023"},
            {"countryiso3code": "BRA", "value": 40, "date": "2023"},
            {"countryiso3code": "CAN", "value": 20, "date": "2023"},
            {"countryiso3code": "CHN", "value": 30, "date": "2023"},
        ]
        ranked = rank_records(rows, self.countries, ascending=True)
        self.assertEqual([x["value"] for x in ranked], [10, 20, 30, 40, 99])

    def test_child_mortality_is_paused_until_accurate_visuals_exist(self):
        self.assertFalse(TOPICS["child_mortality"].get("enabled", True))
        self.assertFalse(TOPICS["urban_population"].get("enabled", True))
        self.assertFalse(TOPICS["population_density"].get("enabled", True))
        self.assertNotIn("child_mortality", [select_topic_for_run(40 + i, 1) for i in range(len(TOPICS))])

    def test_topic_rotation_advances_on_rerun(self):
        first_attempt = select_topic_for_run(40, 1)
        rerun = select_topic_for_run(40, 2)
        self.assertNotEqual(first_attempt, rerun)

    def test_earthquake_ranking_uses_numeric_usgs_magnitudes(self):
        features = [
            {"id":"a","properties":{"place":"Alaska","mag":5.2,"time":1000,"url":"https://earthquake.usgs.gov/a"}},
            {"id":"b","properties":{"place":"Japan","mag":6.4,"time":2000,"url":"https://earthquake.usgs.gov/b"}},
            {"id":"c","properties":{"place":"Chile","mag":None,"time":3000,"url":"https://earthquake.usgs.gov/c"}},
            {"id":"d","properties":{"place":"Invalid","mag":9.9,"time":4000,"url":"https://example.com/d"}},
        ]
        ranked = rank_earthquakes(features, limit=2)
        self.assertEqual([x["place"] for x in ranked], ["Japan", "Alaska"])
        self.assertEqual(ranked[0]["magnitude"], 6.4)

    def test_earthquake_output_cites_each_usgs_event(self):
        ranked = [
            {"place":f"Place {i}","magnitude":7.0-i*0.4,"time":1000+i,"url":f"https://earthquake.usgs.gov/event/{i}"}
            for i in range(5)
        ]
        short, research, narration = build_earthquake_output(
            "unused AI hook", "Follow for more.", ranked,
            {"trend_feed_available":True,"trends":[]},
        )
        self.assertEqual(short["category"], "science_space")
        self.assertEqual(len(research["sources"]), 5)
        self.assertTrue(all(x["url"].startswith("https://earthquake.usgs.gov/") for x in research["sources"]))
        self.assertIn("last 24 hours", short["scenes"][0]["text"])
        self.assertIn("magnitude 5.4", narration)

    def test_local_execution_has_safe_fallback(self):
        self.assertEqual(select_topic_for_run(None), FALLBACK_TOPIC)

    def test_apod_excerpt_is_clean_and_limited(self):
        excerpt = apod_caption_excerpt("<p>Stars form inside dense clouds. This second sentence is longer.</p>", max_words=5)
        self.assertEqual(excerpt, "Stars form inside dense clouds.")
        self.assertLessEqual(len(excerpt.split()), 5)

    def test_nasa_apod_builds_non_ranking_short_with_source(self):
        item = {"title": "The Pillars of Creation",
            "explanation": "A striking view of star formation inside a cloud of gas and dust.",
            "url": "https://science.nasa.gov/asset/hubble/pillars/",
            "image_url": "https://science.nasa.gov/example.jpg", "date": "2026-12-09",
            "copyright": "NASA, ESA"}
        short, research, narration = build_nasa_apod_output(
            item, "Follow for more.", {"trend_feed_available": True, "trends": []})
        self.assertEqual(short["format"], "surprising_fact")
        self.assertEqual(short["category"], "science_space")
        self.assertEqual([s["type"] for s in short["scenes"]], ["hook", "item", "end"])
        self.assertEqual(research["sources"][0]["url"], item["url"])
        self.assertIn("Pillars of Creation", narration)
        self.assertIn("NASA, ESA", research["image_credit"])
    def test_nasa_apod_is_registered_as_non_ranking_topic(self):
        topic = TOPICS["nasa_apod"]
        self.assertEqual(topic["provider"], "nasa_apod")
        self.assertEqual(topic["format"], "surprising_fact")
        self.assertEqual(topic["category"], "science_space")


if __name__ == "__main__":
    unittest.main()
