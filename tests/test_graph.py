from retrieval.cypher_validator import validate_cypher
from retrieval.text_to_cypher import text_to_cypher
from graph.entities import resolve_entities_in_query


class TestCypherValidator:
    def test_rejects_write(self):
        try:
            validate_cypher("CREATE (n:Test {name: 'x'}) RETURN n")
            assert False, "should raise"
        except ValueError:
            pass

    def test_accepts_match(self):
        validate_cypher("MATCH (n) RETURN n LIMIT 5")


class TestTextToCypher:
    def test_co_mention_state_georgia(self):
        cypher, reason = text_to_cypher("哪些解密文件提到国务院和格鲁吉亚")
        assert "美国国务院" in cypher or "格鲁吉亚" in cypher
        assert reason

    def test_entity_grey_aliens(self):
        entities = resolve_entities_in_query("小灰人是什么")
        assert any(e["name"] == "小灰人" for e in entities)

    def test_entity_sirians(self):
        entities = resolve_entities_in_query("天狼星人有什么特征")
        assert any(e["name"] == "天狼星人" for e in entities)
