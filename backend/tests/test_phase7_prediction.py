"""Phase 7 tests: Predictive ETA and Delay Intelligence.

Tests prediction engine, model evaluation, and API endpoints.
"""
import pytest
import pytest_asyncio
from datetime import datetime, timezone, timedelta
from app.services.prediction import PredictionEngine, get_prediction_engine


class TestPredictionEngine:
    """Test the prediction engine."""

    @pytest.mark.asyncio
    async def test_predict_eta(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        engine = PredictionEngine()
        result = await engine.predict_eta(db_session, "12301", "NDLS")
        assert result is not None
        assert result["train_number"] == "12301"
        assert result["station_code"] == "NDLS"
        assert "predicted_arrival" in result
        assert "delay_minutes" in result
        assert "confidence" in result
        assert "model_version" in result
        assert "method" in result
        assert result["method"] == "statistical"

    @pytest.mark.asyncio
    async def test_predict_eta_not_found_train(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        engine = PredictionEngine()
        result = await engine.predict_eta(db_session, "99999", "NDLS")
        assert result is None

    @pytest.mark.asyncio
    async def test_predict_eta_not_found_station(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        engine = PredictionEngine()
        result = await engine.predict_eta(db_session, "12301", "ZZZZZ")
        assert result is None

    @pytest.mark.asyncio
    async def test_predict_delay(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        engine = PredictionEngine()
        result = await engine.predict_delay(db_session, "12301", "AGC")
        assert result is not None
        assert "predicted_delay_minutes" in result
        assert "confidence" in result
        assert "uncertainty_minutes" in result

    @pytest.mark.asyncio
    async def test_historical_punctuality(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        engine = PredictionEngine()
        result = await engine.get_historical_punctuality(db_session, "12301")
        assert result is not None
        assert "train_number" in result
        assert "sample_size" in result
        assert "pct_on_time" in result or result["sample_size"] == 0

    @pytest.mark.asyncio
    async def test_model_evaluation(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        engine = PredictionEngine()
        evaluation = await engine.evaluate_model(db_session)
        assert len(evaluation) >= 1
        assert "metric" in evaluation[0]
        assert "value" in evaluation[0]

    @pytest.mark.asyncio
    async def test_prediction_caching(self, db_session):
        from app.services.seed_data import ensure_seed_data
        await ensure_seed_data(db_session)
        await db_session.commit()

        engine = PredictionEngine()
        # First call
        r1 = await engine.predict_eta(db_session, "12301", "NDLS")
        # Second call - should be cached
        r2 = await engine.predict_eta(db_session, "12301", "NDLS")
        assert r1["predicted_arrival"] == r2["predicted_arrival"]


@pytest.mark.asyncio
class TestPredictionAPI:
    """Test prediction API endpoints."""

    @pytest.mark.asyncio
    async def test_eta_prediction(self, auth_client):
        resp = await auth_client.get("/api/v1/predict/eta/12301/NDLS")
        assert resp.status_code == 200
        data = resp.json()
        assert data["train_number"] == "12301"
        assert data["station_code"] == "NDLS"
        assert "predicted_arrival" in data
        assert "confidence" in data

    @pytest.mark.asyncio
    async def test_eta_prediction_train_not_found(self, auth_client):
        resp = await auth_client.get("/api/v1/predict/eta/99999/NDLS")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_eta_prediction_station_not_found(self, auth_client):
        resp = await auth_client.get("/api/v1/predict/eta/12301/ZZZZZ")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_delay_prediction(self, auth_client):
        resp = await auth_client.get("/api/v1/predict/delay/12301/AGC")
        assert resp.status_code == 200
        data = resp.json()
        assert "predicted_delay_minutes" in data

    @pytest.mark.asyncio
    async def test_punctuality(self, auth_client):
        resp = await auth_client.get("/api/v1/predict/punctuality/12301")
        assert resp.status_code == 200
        data = resp.json()
        assert "train_number" in data
        assert "sample_size" in data

    @pytest.mark.asyncio
    async def test_model_evaluation(self, auth_client):
        resp = await auth_client.get("/api/v1/predict/evaluation")
        assert resp.status_code == 200
        data = resp.json()
        assert "evaluation" in data
        assert "model_version" in data

    @pytest.mark.asyncio
    async def test_prediction_report(self, auth_client):
        resp = await auth_client.get("/api/v1/predict/report")
        assert resp.status_code == 200
        data = resp.json()
        assert "predictions" in data
        assert "evaluation" in data
        assert "model_version" in data
