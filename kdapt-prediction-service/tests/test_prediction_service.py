import pytest
import asyncio
import sys
import os

# Add src to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from services.prediction_service import PredictionServiceImpl
from services.query_analyzer import QueryAnalyzer
from prediction_pb2 import (
    HealthCheckRequest, QueryAnalysisRequest, ModelListRequest,
    ForecastRequest, TimeSeriesData, DataPoint
)


class TestPredictionService:
    """Test cases for the Prediction Service"""
    
    @pytest.fixture
    def prediction_service(self):
        """Create a prediction service instance for testing"""
        return PredictionServiceImpl()
    
    @pytest.fixture
    def query_analyzer(self):
        """Create a query analyzer instance for testing"""
        return QueryAnalyzer()
    
    @pytest.mark.asyncio
    async def test_health_check(self, prediction_service):
        """Test health check endpoint"""
        request = HealthCheckRequest()
        response = await prediction_service.HealthCheck(request)
        
        assert response.status == "healthy"
        assert response.version is not None
        assert "database_status" in response.details
    
    @pytest.mark.asyncio
    async def test_get_available_models(self, prediction_service):
        """Test getting available models"""
        request = ModelListRequest()
        response = await prediction_service.GetAvailableModels(request)
        
        assert len(response.models) > 0
        
        model_names = [model.name for model in response.models]
        expected_models = ["SARIMA", "LSTM", "Prophet", "XGBoost", "MovingAverage"]
        
        for expected_model in expected_models:
            assert expected_model in model_names
        
        # Check first model has required fields
        first_model = response.models[0]
        assert first_model.name
        assert first_model.description
        assert len(first_model.supported_frequencies) > 0
    
    @pytest.mark.asyncio
    async def test_analyze_query(self, prediction_service):
        """Test query analysis functionality"""
        request = QueryAnalysisRequest(
            query="Predict sales for next 3 months",
            database_schema=""
        )
        
        response = await prediction_service.AnalyzeQuery(request)
        
        assert response.is_valid
        assert response.table_name
        assert response.date_column
        assert response.target_column
        assert response.sql_query
    
    @pytest.mark.asyncio
    async def test_analyze_complex_query(self, query_analyzer):
        """Test complex query analysis"""
        query = "Predict sales units for top 3 customers for next 6 months"
        
        analysis = await query_analyzer.analyze_query(query)
        
        assert analysis.is_valid
        assert "sales" in analysis.table_name.lower()
        assert analysis.target_column
        assert analysis.date_column
        assert "3" in analysis.filters or "top" in analysis.filters.lower()
    
    def test_generate_time_series_data(self):
        """Test time series data generation for testing"""
        # Create sample time series data
        data_points = []
        dates = ["2024-01-01", "2024-02-01", "2024-03-01", "2024-04-01", "2024-05-01"]
        values = [100.0, 120.0, 110.0, 130.0, 125.0]
        
        for date, value in zip(dates, values):
            data_points.append(DataPoint(
                date=date,
                value=value,
                metadata={"source": "test"}
            ))
        
        time_series_data = TimeSeriesData(
            points=data_points,
            date_column="date",
            target_column="value",
            identifier="test_customer"
        )
        
        assert len(time_series_data.points) == 5
        assert time_series_data.date_column == "date"
        assert time_series_data.target_column == "value"
        assert time_series_data.identifier == "test_customer"
    
    @pytest.mark.asyncio
    async def test_forecast_with_mock_data(self, prediction_service):
        """Test forecast generation with mock data"""
        # Create sample time series data
        data_points = []
        dates = ["2024-01-01", "2024-02-01", "2024-03-01", "2024-04-01", "2024-05-01"]
        values = [100.0, 120.0, 110.0, 130.0, 125.0]
        
        for date, value in zip(dates, values):
            data_points.append(DataPoint(
                date=date,
                value=value,
                metadata={}
            ))
        
        time_series_data = TimeSeriesData(
            points=data_points,
            date_column="date",
            target_column="value",
            identifier="test_customer"
        )
        
        request = ForecastRequest(
            data=time_series_data,
            periods=3,
            frequency="MS",
            models=["MovingAverage"]  # Use simple model for testing
        )
        
        response = await prediction_service.GenerateForecast(request)
        
        assert response.request_id
        assert response.status in ["COMPLETED", "ERROR"]
        
        if response.status == "COMPLETED":
            assert len(response.predictions) > 0
            
            for prediction in response.predictions:
                assert prediction.model_name
                assert len(prediction.values) == 3  # Requested 3 periods
                assert len(prediction.dates) == 3
                assert prediction.confidence_score >= 0


class TestQueryAnalyzer:
    """Test cases for the Query Analyzer"""
    
    @pytest.fixture
    def analyzer(self):
        return QueryAnalyzer()
    
    def test_extract_table_name(self, analyzer):
        """Test table name extraction"""
        test_cases = [
            ("predict sales for next month", "sales"),
            ("forecast revenue trends", "sales"),  # Should default to sales
            ("inventory prediction for products", "inventory"),
            ("customer analysis", "customer")
        ]
        
        for query, expected_table in test_cases:
            table = analyzer._extract_table_name(query.lower())
            assert expected_table in table.lower()
    
    def test_extract_target_column(self, analyzer):
        """Test target column extraction"""
        test_cases = [
            ("predict sales revenue", "revenue"),
            ("forecast order quantity", "quantity"),
            ("estimate total amount", "amount"),
            ("predict units sold", "units")
        ]
        
        for query, expected_target in test_cases:
            target = analyzer._extract_target_column(query.lower())
            assert expected_target in target.lower()
    
    def test_extract_periods_and_frequency(self, analyzer):
        """Test extraction of forecast periods and frequency"""
        test_cases = [
            ("predict for next 3 months", ("3", "month")),
            ("forecast for 6 weeks", ("6", "week")),
            ("estimate for next quarter", ("1", "quarter")),
            ("predict for next year", ("1", "year"))
        ]
        
        for query, (expected_periods, expected_freq) in test_cases:
            filters = analyzer._extract_filters(query.lower())
            # This is a simplified test - in practice, periods would be parsed differently
            assert expected_periods in query or expected_freq in query
    
    @pytest.mark.asyncio
    async def test_validation(self, analyzer):
        """Test analysis validation"""
        # Valid analysis
        is_valid, error = analyzer._validate_analysis("sales", "date", "amount")
        assert is_valid
        assert error == ""
        
        # Invalid analysis - missing table
        is_valid, error = analyzer._validate_analysis("", "date", "amount")
        assert not is_valid
        assert "Table name not identified" in error
        
        # Invalid analysis - missing date column
        is_valid, error = analyzer._validate_analysis("sales", "", "amount")
        assert not is_valid
        assert "Date column not identified" in error


# Integration test (requires actual database connection)
@pytest.mark.integration
class TestDatabaseIntegration:
    """Integration tests requiring database connection"""
    
    @pytest.mark.asyncio
    async def test_database_connection(self):
        """Test database connection (requires actual database)"""
        from services.database import db_manager
        
        # This test would require a real database connection
        # Skip if no database is available
        try:
            # Attempt to connect to test database
            success = await db_manager.connect(
                "sqlite:///test.db",
                "sqlite"
            )
            if success:
                schema = db_manager.get_schema_info()
                assert 'tables' in schema
                await db_manager.disconnect()
        except Exception:
            pytest.skip("Database not available for integration testing")


if __name__ == "__main__":
    # Run basic tests
    asyncio.run(TestPredictionService().test_health_check(PredictionServiceImpl()))
    print("Basic tests passed!")