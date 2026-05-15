import pathlib

import pytest

from utils.vectoriser import Vectoriser

MODEL_CACHED = (
    pathlib.Path("/tmp/embedding_model/model_optimized.onnx").exists()
)


@pytest.mark.skipif(not MODEL_CACHED, reason="ONNX model not downloaded")
class TestVectoriser:
    def test_instantiation(self):
        v = Vectoriser()
        assert v is not None

    def test_embed_returns_list_of_floats(self):
        v = Vectoriser()
        result = v.embed("hello world")
        assert isinstance(result, list)
        assert all(isinstance(x, float) for x in result)
        assert len(result) == 384

    def test_embed_batch(self):
        v = Vectoriser()
        results = v.embed_batch(["hello", "world"])
        assert len(results) == 2
        assert all(len(r) == 384 for r in results)
        assert all(isinstance(x, float) for r in results for x in r)

    def test_embed_consistent(self):
        v = Vectoriser()
        r1 = v.embed("test")
        r2 = v.embed("test")
        assert r1 == r2

    def test_embed_different_inputs(self):
        v = Vectoriser()
        r1 = v.embed("Artificial Intelligence")
        r2 = v.embed("Cooking pasta")
        assert r1 != r2
