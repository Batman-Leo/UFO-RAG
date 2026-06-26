from agents.entities import detect_opinion_entity, normalize_opinion_query


class TestOpinionEntities:
    def test_detect_typo_baxia(self):
        assert detect_opinion_entity("巴峡到底是谁") == "巴夏"

    def test_normalize_typo_query(self):
        q = normalize_opinion_query("巴峡到底是谁")
        assert "巴夏" in q
        assert "Bashar" in q
