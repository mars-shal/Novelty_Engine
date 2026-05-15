import pytest

from utils.vectoriser import Vectoriser


@pytest.mark.skipif(True, reason="Requires model download")
class TestVectoriser:
    def test_instantiation(self):
        v = Vectoriser()
        assert v is not None

    def test_embed_returns_list_of_floats(self):
        v = Vectoriser()
        result = v.embed("hello world")
        assert isinstance(result, list)
        assert all(isinstance(x, float) for x in result)
