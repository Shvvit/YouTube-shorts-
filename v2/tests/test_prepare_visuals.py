import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from unittest.mock import Mock, patch

from prepare_visuals import MIN_RELEVANCE_SCORE, choose_visual_layout, fallback_anchor, image_query_variants, is_near_duplicate_title, score_match


class VisualSearchTests(unittest.TestCase):
    def test_subject_specific_visual_aliases_keep_the_main_object_visible(self):
        frog = image_query_variants("wood frog Rana sylvatica full body in winter snow")
        machine = image_query_variants("Antikythera mechanism complete bronze astronomical computer")
        self.assertIn("Wood frog", frog)
        self.assertIn("Wood frog Rana sylvatica", frog)
        self.assertIn("wood frog Rana sylvatica full body wildlife photograph", frog)
        self.assertIn("Antikythera mechanism", machine)
        self.assertIn("Antikythera mechanism reconstruction", machine)
        tardigrade = image_query_variants("tardigrade microscope moss water bear")
        self.assertIn("tardigrade", tardigrade)
        self.assertIn("tardigrade scanning electron microscope", tardigrade)
        self.assertIn("Antikythera mechanism complete bronze astronomical computer artifact", machine)

    def test_pistol_shrimp_aliases_cover_scientific_name_and_distinct_views(self):
        variants = image_query_variants(
            "pistol shrimp snapping claw coral reef", "pistol shrimp"
        )
        self.assertIn("Alpheus snapping shrimp underwater", variants)
        self.assertIn("Alpheus heterochaelis pistol shrimp", variants)
        self.assertIn("snapping shrimp cavitation bubble high speed", variants)
        score = score_match(
            "Alpheus heterochaelis pistol shrimp underwater",
            "Alpheus heterochaelis snapping shrimp underwater",
            [],
            "",
            "pistol shrimp",
        )
        self.assertGreaterEqual(score, MIN_RELEVANCE_SCORE)

    def test_antikythera_and_aircraft_queries_seek_distinct_photo_views(self):
        antikythera = image_query_variants(
            "Antikythera mechanism gears x ray reconstruction", "Antikythera mechanism"
        )
        self.assertIn("Antikythera mechanism bronze fragments shipwreck", antikythera)
        self.assertIn("Antikythera mechanism gears x ray CT scan", antikythera)
        shipwreck = image_query_variants("Antikythera mechanism shipwreck divers underwater")
        gears = image_query_variants("Antikythera mechanism gears x ray reconstruction")
        dial = image_query_variants("Antikythera mechanism celestial cycles astronomical dial")
        self.assertIn("Antikythera shipwreck sponge divers underwater archaeology", shipwreck)
        self.assertIn("Antikythera mechanism X ray tomography gear fragments", gears)
        self.assertIn("Antikythera mechanism front dial astronomical calendar reconstruction", dial)
        aircraft = image_query_variants(
            "de Havilland Comet 1 square passenger windows", ""
        )
        self.assertIn("de Havilland Comet fuselage pressure tank fatigue test", aircraft)

    def test_russian_federation_has_a_common_name_alias(self):
        variants = image_query_variants(
            "Russian Federation Siberia wilderness aerial", "Siberia"
        )
        self.assertIn("Russia Siberia wilderness aerial", variants)
        self.assertIn("Siberia Russia taiga forest aerial", variants)

    def test_city_anchors_have_searchable_fallbacks(self):
        karachi = image_query_variants("Pakistan Karachi skyline crowded streets", "Karachi")
        shanghai = image_query_variants("China Shanghai skyline aerial", "Shanghai")
        self.assertIn("Karachi Pakistan city skyline aerial", karachi)
        self.assertIn("Shanghai China Pudong skyline at night", shanghai)

    def test_new_topic_families_have_broad_image_fallbacks(self):
        electricity = image_query_variants(
            "Central African Republic rural village electricity power lines at dusk"
        )
        pollution = image_query_variants("India countries with highest fine-particle air pollution")
        renewables = image_query_variants("Denmark countries powered most by renewable energy")
        self.assertIn("electricity pylons power lines electrical grid", electricity)
        self.assertIn("air pollution smog haze industrial emissions", pollution)
        self.assertIn("renewable energy biomass hydroelectric dam", renewables)
        self.assertIn("solar farm photovoltaic panels", renewables)
        self.assertIn("wind farm wind turbines", renewables)
        self.assertIn("hydroelectric dam reservoir", renewables)
        self.assertIn("biomass power plant", renewables)
        self.assertGreaterEqual(
            score_match("solar farm photovoltaic panels", "File: Solar farm with photovoltaic panels", [], ""),
            MIN_RELEVANCE_SCORE,
        )
        self.assertGreaterEqual(
            score_match("wind farm wind turbines", "Wind farm with wind turbines", [], ""),
            MIN_RELEVANCE_SCORE,
        )
        self.assertGreaterEqual(
            score_match("hydroelectric dam reservoir", "Hydroelectric dam and reservoir", [], ""),
            MIN_RELEVANCE_SCORE,
        )
        longevity = image_query_variants("Monaco Monte Carlo harbor coastline aerial", "Monaco")
        self.assertIn("Monte Carlo Monaco harbor coastline aerial", longevity)
        self.assertGreaterEqual(
            score_match("Monaco Monte Carlo harbor coastline aerial", "Monaco Monte Carlo harbor coastline", [], "", "Monaco"),
            MIN_RELEVANCE_SCORE,
        )
        internet = image_query_variants("Luxembourg global internet network digital connectivity")
        self.assertIn("data center server racks", internet)
        self.assertIn("submarine internet cable landing station", internet)
        self.assertIn("Gibraltar Rock town aerial view", image_query_variants("Gibraltar town Rock of Gibraltar aerial", "Gibraltar"))
        self.assertIn("Singapore Marina Bay skyline aerial", image_query_variants("Singapore Marina Bay skyline aerial", "Singapore"))
        self.assertIn("Macau Cotai skyline aerial", image_query_variants("Macau Cotai skyline high rise towers aerial", "Macau"))
        # Match aliases against the actual image_query values used by TOPICS,
        # not only their display titles.
        self.assertIn("healthy ageing elderly people longevity", image_query_variants("elderly people active healthy longevity"))
        self.assertIn("industrial smokestacks coal power plant", image_query_variants("industrial smokestacks city air pollution"))
        self.assertIn("tropical rainforest canopy", image_query_variants("vast tropical rainforest aerial canopy"))
        self.assertIn("megacity skyline dense city buildings", image_query_variants("dense megacity skyline aerial"))
        self.assertIn("crowded city apartment buildings aerial", image_query_variants("extremely dense city aerial crowded buildings"))
        job_searches = image_query_variants("busy job center city workers")
        self.assertIn("job seekers employment office", job_searches)
        self.assertIn("job interview office", job_searches)
        self.assertIn("job fair recruitment event", job_searches)
        self.assertGreaterEqual(
            score_match("job interview office", "Job interview in an office", [], ""),
            MIN_RELEVANCE_SCORE,
        )
        self.assertIn("pediatric hospital care", image_query_variants("public health pediatric care hospital"))
        self.assertIn("container port cargo ships", image_query_variants("container port cargo ships global trade aerial"))

    def test_earthquake_visuals_have_distinct_scientific_fallbacks(self):
        variants = image_query_variants("seismograph earthquake seismic waves tectonic fault")
        self.assertIn("earthquake damage collapsed buildings rubble", variants)
        self.assertIn("tectonic fault line earthquake seismic waves", variants)
        self.assertIn("seismograph earthquake monitoring instrument", variants)
        for query in variants[1:]:
            self.assertGreaterEqual(score_match(query, query, [], ""), MIN_RELEVANCE_SCORE)

    def test_regional_anchor_relaxes_to_country_only_for_fallback_queries(self):
        self.assertEqual(fallback_anchor("Siberia", 0), "Siberia")
        self.assertEqual(fallback_anchor("Siberia", 1), "Russia")
        self.assertEqual(fallback_anchor("Rockies", 2), "Canada")
        self.assertEqual(fallback_anchor("New York", 1), "New York")

    def test_multiword_subject_anchor_requires_the_complete_object(self):
        weak = score_match(
            "wood frog Rana sylvatica full body wildlife photograph",
            "A frog frozen in ice",
            [],
            "",
            "wood frog",
        )
        strong = score_match(
            "wood frog Rana sylvatica full body wildlife photograph",
            "Wood frog Rana sylvatica in winter snow",
            [],
            "",
            "wood frog",
        )
        self.assertEqual(weak, 0)
        self.assertGreaterEqual(strong, MIN_RELEVANCE_SCORE)

    def test_wood_frog_search_rejects_tadpoles_and_accepts_adults(self):
        tadpole = score_match("wood frog", "Wood frog tadpole", [], "", "wood frog")
        adult = score_match("wood frog", "Adult wood frog in winter", [], "", "wood frog")
        self.assertEqual(tadpole, 0)
        self.assertGreaterEqual(adult, MIN_RELEVANCE_SCORE)

    def test_antikythera_visual_must_show_a_reconstruction_or_replica(self):
        fragment = score_match(
            "Antikythera mechanism complete bronze astronomical computer artifact museum",
            "The Antikythera Mechanism",
            [],
            "",
            "Antikythera mechanism",
        )
        replica = score_match(
            "Antikythera mechanism reconstruction",
            "0145 Archaeological Museum Athens Reconstruction of the Antikythera mechanism",
            [],
            "",
            "Antikythera mechanism",
        )
        self.assertEqual(fragment, 0)
        self.assertGreaterEqual(replica, MIN_RELEVANCE_SCORE)

    def test_wood_frog_anchor_rejects_other_species_and_larvae(self):
        australian = score_match(
            "wood frog Rana sylvatica full body",
            "Australian Wood Frog",
            [],
            "",
            "Rana sylvatica",
        )
        north_american = score_match(
            "wood frog Rana sylvatica full body",
            "Wood Frog from White Clay Creek Delaware",
            [],
            "",
            "Rana sylvatica",
        )
        tadpole = score_match(
            "wood frog Rana sylvatica",
            "Wood frog tadpole",
            [],
            "",
            "Rana sylvatica",
        )
        self.assertEqual(australian, 0)
        self.assertEqual(tadpole, 0)
        self.assertGreaterEqual(north_american, MIN_RELEVANCE_SCORE)

    def test_tardigrade_catalog_synonym_is_a_valid_exact_subject(self):
        score = score_match(
            "tardigrade water bear microscope",
            "Water bear 1773",
            [],
            "",
            "tardigrade",
        )
        self.assertGreaterEqual(score, MIN_RELEVANCE_SCORE)

    def test_anchor_rejects_a_different_city_even_if_topic_words_overlap(self):
        score = score_match(
            "New York Wall Street skyline",
            "Toronto skyline from CN Tower",
            ["financial district", "city skyline"],
            "Toronto waterfront",
            "New York",
        )
        self.assertEqual(score, 0)

    def test_single_generic_word_is_not_a_valid_visual_match(self):
        score = score_match(
            "Guinea-Bissau wind turbines solar panels renewable energy",
            "File: Artificial welling hydroelectric energy diagram",
            [],
            "",
            "",
        )
        self.assertLess(score, MIN_RELEVANCE_SCORE)

    def test_valid_anchor_and_location_are_scored(self):
        score = score_match(
            "Germany Frankfurt skyline",
            "Frankfurt skyline with river Main",
            ["Frankfurt", "Germany"],
            "Frankfurt city centre",
            "Frankfurt",
        )
        self.assertGreaterEqual(score, MIN_RELEVANCE_SCORE)

    def test_near_duplicate_photo_series_titles_are_rejected(self):
        used = {"Pacific Partnership 2022 conducts pediatric care at Solomon Islands National Referral Hospital (7401352).jpg"}
        self.assertTrue(is_near_duplicate_title("Pacific Partnership 2022 conducts pediatric care at Solomon Islands National Referral Hospital (7401353).jpg", used))
        self.assertFalse(is_near_duplicate_title("Aerial view of Singapore Marina Bay skyline.jpg", used))

    def test_antikythera_photo_series_variants_are_rejected(self):
        used = {"The Antikythera Mechanism (3209887483)"}
        self.assertTrue(is_near_duplicate_title("The Antikythera Mechanism (3209890679)", used))

    def test_quality_gate_rejects_nearly_black_image(self):
        from io import BytesIO
        from PIL import Image
        from prepare_visuals import assess_image_quality

        buffer = BytesIO()
        Image.new("RGB", (900, 900), (2, 3, 5)).save(buffer, format="JPEG")
        result = assess_image_quality(buffer.getvalue())
        self.assertFalse(result["ok"])
        self.assertLess(result["brightness"], 28)

    def test_quality_gate_accepts_detailed_well_lit_image(self):
        from io import BytesIO
        from PIL import Image, ImageDraw
        from prepare_visuals import assess_image_quality

        image = Image.new("RGB", (1000, 1000), "skyblue")
        draw = ImageDraw.Draw(image)
        for x in range(0, 1000, 40):
            draw.rectangle((x, 250, x + 20, 950), fill=(40 + (x % 150), 55, 75))
        buffer = BytesIO()
        image.save(buffer, format="JPEG")
        result = assess_image_quality(buffer.getvalue())
        self.assertTrue(result["ok"], result)
        self.assertGreaterEqual(result["width"], 640)

    def test_minimum_visual_relevance_requires_more_than_one_generic_overlap(self):
        weak = score_match("country wind turbines solar renewable energy", "hydroelectric energy diagram", [], "")
        strong = score_match("wind turbines solar panels renewable energy", "wind turbines solar panels renewable energy farm", [], "")
        self.assertLess(weak, MIN_RELEVANCE_SCORE)
        self.assertGreaterEqual(strong, MIN_RELEVANCE_SCORE)


    def test_layout_hides_photo_when_copy_is_too_dense(self):
        scene = {"title": "A long fact", "text": "x" * 150, "image": "assets/example.jpg"}
        self.assertEqual(choose_visual_layout(scene, 2), "none")

    def test_layout_hides_photo_when_no_asset_exists(self):
        scene = {"title": "Short fact", "text": "A concise explanation."}
        self.assertEqual(choose_visual_layout(scene, 1), "none")

    def test_short_copy_keeps_photo_level_with_text(self):
        scene = {"title": "GEARS OF THE SKY", "text": "Gears tracked stars and eclipses.", "image": "assets/example.jpg"}
        self.assertEqual(choose_visual_layout(scene, 3), "side")

    def test_longer_copy_uses_bottom_composition(self):
        scene = {"title": "Long fact", "text": "x" * 90, "image": "assets/example.jpg"}
        self.assertEqual(choose_visual_layout(scene, 3), "bottom")


    def test_catalog_lookup_retries_transient_timeout(self):
        from prepare_visuals import get_json_with_backoff

        good = Mock()
        good.status_code = 200
        good.json.return_value = {"results": []}
        with patch("prepare_visuals.requests.get", side_effect=[__import__("requests").Timeout("timeout"), good]) as request, patch("prepare_visuals.time.sleep"):
            result = get_json_with_backoff("https://catalog.example/api", {}, attempts=3)
        self.assertEqual(result, {"results": []})
        self.assertEqual(request.call_count, 2)

    def test_catalog_lookup_retries_gateway_errors(self):
        from prepare_visuals import get_json_with_backoff

        gateway = Mock()
        gateway.status_code = 504
        gateway.raise_for_status.side_effect = __import__("requests").HTTPError("504")
        good = Mock()
        good.status_code = 200
        good.json.return_value = {"query": {"pages": {}}}
        with patch("prepare_visuals.requests.get", side_effect=[gateway, good]) as request, patch("prepare_visuals.time.sleep"):
            result = get_json_with_backoff("https://catalog.example/api", {}, attempts=3)
        self.assertEqual(result, {"query": {"pages": {}}})
        self.assertEqual(request.call_count, 2)


    def test_leidenfrost_visuals_have_distinct_search_aliases(self):
        variants = image_query_variants(
            "Leidenfrost effect high speed water droplet vapor", "water droplet"
        )
        self.assertIn("water droplet levitating on hot plate experiment", variants)
        self.assertIn("dancing water droplets hot pan Leidenfrost phenomenon", variants)
        self.assertIn("Leidenfrost effect hot plate water drops science experiment", variants)

    def test_gyroscope_story_has_multiple_precise_image_searches(self):
        variants = image_query_variants(
            "spinning top gyroscope physics experiment close up", "spinning top"
        )
        self.assertIn("gyroscope precession tabletop physics experiment", variants)
        self.assertIn("toy gyroscope spinning demonstration", variants)
        self.assertIn("spinning top angular momentum experiment", variants)

    def test_same_subject_fallback_creates_a_distinct_crop_file(self):
        from PIL import Image, ImageDraw
        from prepare_visuals import create_visual_variant

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.jpg"
            image = Image.new("RGB", (1200, 900), "white")
            draw = ImageDraw.Draw(image)
            draw.rectangle((100, 100, 500, 700), fill="navy")
            draw.rectangle((650, 200, 1100, 800), fill="orange")
            image.save(source, format="JPEG")
            with patch("prepare_visuals.ASSETS", root):
                variant = create_visual_variant("source.jpg", 2)
            self.assertTrue((root / variant).is_file())
            self.assertNotEqual(variant, "source.jpg")
            with Image.open(root / variant) as crop:
                self.assertEqual(crop.size, (1200, 900))

    def test_species_anchor_rejects_tadpoles_and_other_frogs(self):
        from prepare_visuals import score_match

        self.assertEqual(score_match(
            "adult wood frog winter wildlife",
            "Wood frog tadpole",
            ["amphibian"],
            "Rana sylvatica tadpole",
            "Rana sylvatica",
        ), 0)
        self.assertEqual(score_match(
            "adult wood frog winter wildlife",
            "Australian Wood Frog",
            ["amphibian"],
            "Litoria species",
            "Rana sylvatica",
        ), 0)
        self.assertGreaterEqual(score_match(
            "adult wood frog winter wildlife",
            "Adult Wood Frog",
            ["Rana sylvatica"],
            "adult amphibian",
            "Rana sylvatica",
        ), 8)

    def test_pistol_shrimp_anchor_accepts_family_name(self):
        from prepare_visuals import score_match

        self.assertGreaterEqual(score_match(
            "Alpheidae snapping shrimp underwater macro",
            "Alpheidae",
            ["snapping shrimp"],
            "marine crustacean",
            "pistol shrimp",
        ), 8)

    def test_visual_reuse_limit_rejects_repeated_crops(self):
        from prepare_visuals import validate_reused_visual_count

        assets = [
            {"scene": 2, "reused": True, "note": "Distinct reframed crop of a verified image"},
            {"scene": 3, "reused": True, "note": "Distinct reframed crop of a verified image"},
        ]
        with self.assertRaises(SystemExit):
            validate_reused_visual_count(assets, maximum=1)

    def test_visual_reuse_limit_allows_one_crop(self):
        from prepare_visuals import validate_reused_visual_count

        validate_reused_visual_count([
            {"scene": 2, "reused": True, "note": "Distinct reframed crop of a verified image"},
        ], maximum=1)

    def test_exact_duplicate_titles_are_rejected_case_and_whitespace_insensitively(self):
        from prepare_visuals import is_excluded_title

        used = {"Bigclaw snapping shrimp"}
        self.assertTrue(is_excluded_title("  BIGCLAW   snapping shrimp ", used))
        self.assertFalse(is_excluded_title("Bigclaw snapping shrimp underwater macro", used))

    def test_openverse_tag_search_aliases_cover_pistol_shrimp_and_gyroscope(self):
        from prepare_visuals import image_query_variants

        shrimp = image_query_variants("pistol shrimp cavitation bubble underwater", "pistol shrimp")
        gyro = image_query_variants("spinning top refuses to fall gyroscope", "spinning top")
        self.assertIn("snapping shrimp cavitation bubble high speed", shrimp)
        self.assertIn("gyroscope precession tabletop physics experiment", gyro)


    def test_openverse_returns_a_verified_matching_candidate(self):
        from prepare_visuals import find_openverse_image

        result = {
            "id": "openverse-shrimp-1",
            "title": "Alpheus heterochaelis pistol shrimp underwater",
            "url": "https://images.example/shrimp.jpg",
            "foreign_landing_url": "https://example.org/shrimp",
            "license": "by",
            "license_version": "4.0",
            "license_url": "https://creativecommons.org/licenses/by/4.0/",
            "creator": "Photographer",
            "attribution": "Pistol shrimp photograph",
            "width": 1600,
            "height": 1200,
            "filetype": "jpg",
            "tags": [{"name": "snapping shrimp"}],
        }
        candidate = {"title": result["title"], "url": result["url"]}
        with patch("prepare_visuals.get_json_with_backoff", return_value={"results": [result]}), \\
             patch("prepare_visuals.quality_checked_candidate", return_value=candidate) as quality_check:
            found = find_openverse_image(
                "pistol shrimp underwater", "pistol shrimp"
            )
        self.assertEqual(found, candidate)
        quality_check.assert_called_once()
        self.assertEqual(quality_check.call_args.args[0][0]["provider"], "Openverse")


if __name__ == "__main__":
    unittest.main()
