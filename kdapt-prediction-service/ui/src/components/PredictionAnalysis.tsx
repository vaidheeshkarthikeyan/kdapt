import React, { useState, useEffect } from "react";
import { useParams } from "react-router-dom";
import {
  Box,
  Typography,
  Card,
  CardContent,
  Alert,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  TextField,
  Button,
  Grid,
  Chip,
  CircularProgress,
  Divider,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
  Tooltip,
  IconButton,
  FormLabel,
  Stack,
} from "@mui/material";
import {
  Timeline,
  TrendingUp,
  Analytics,
  AutoGraph,
  Info,
  CalendarToday,
  TrendingDown,
  Schedule,
  Psychology,
} from "@mui/icons-material";
import {
  getDatasetInfo,
  generatePrediction,
  getSessionPredictions,
} from "../services/api";
import {
  realTimeUpdatesService,
  PredictionEvent,
} from "../services/webhookService";
import type {
  DatasetInfo,
  PredictionResult,
  PredictionHistoryItem,
} from "../services/api";

const PredictionAnalysis: React.FC = () => {
  const { sessionId } = useParams<{ sessionId: string }>();

  const [datasetInfo, setDatasetInfo] = useState<DatasetInfo | null>(null);
  const [selectedDateColumn, setSelectedDateColumn] = useState<string>("");
  const [selectedTargetColumn, setSelectedTargetColumn] = useState<string>("");
  const [periods, setPeriods] = useState<number>(3);
  const [frequency, setFrequency] = useState<string>("MS");
  const [selectedModels, setSelectedModels] = useState<string[]>([
    "Prophet",
    "SARIMA",
  ]);
  const [loading, setLoading] = useState(false);
  const [predictions, setPredictions] = useState<PredictionResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedModelInfo, setSelectedModelInfo] = useState<string | null>(
    null,
  );
  const [showOriginalData, setShowOriginalData] = useState(false);
  const [progress, setProgress] = useState<number>(0);
  const [running, setRunning] = useState(false);
  const [currentPredictionId, setCurrentPredictionId] = useState<string | null>(
    null,
  );
  const [predictionHistory, setPredictionHistory] = useState<
    PredictionHistoryItem[]
  >([]);

  const modelDescriptions: Record<
    string,
    {
      name: string;
      description: string;
      bestFor: string;
      color: string;
    }
  > = {
    Prophet: {
      name: "Prophet",
      description:
        "Excellent for business data with clear seasonal patterns, holidays, and trends. Handles missing data well.",
      bestFor: "Business metrics, sales data, website traffic",
      color: "#e3f2fd", // Muted blue
    },
    SARIMA: {
      name: "SARIMA",
      description:
        "Statistical model for seasonal time series. Great for detecting complex patterns but sensitive to data quality.",
      bestFor: "Clean seasonal data, economic indicators",
      color: "#ffebee", // Muted red
    },
    LSTM: {
      name: "LSTM",
      description:
        "Deep learning model that captures complex patterns and long-term dependencies in data.",
      bestFor: "Complex patterns, large datasets, non-linear trends",
      color: "#f3e5f5", // Muted purple
    },
    XGBoost: {
      name: "XGBoost",
      description:
        "Gradient boosting model that works well with multiple features and handles noise effectively.",
      bestFor: "Multi-feature datasets, irregular patterns",
      color: "#fff3e0", // Muted orange
    },
    MovingAverage: {
      name: "Moving Average",
      description:
        "Simple baseline model that smooths data trends. Good for stable, predictable patterns.",
      bestFor: "Baseline comparisons, stable trends",
      color: "#e8f5e8", // Muted green
    },
  };

  const availableModels = Object.keys(modelDescriptions);
  const frequencyOptions = [
    { value: "MS", label: "Monthly" },
    { value: "W", label: "Weekly" },
    { value: "D", label: "Daily" },
  ];

  useEffect(() => {
    if (!sessionId) return;

    const loadDatasetInfo = async () => {
      try {
        const info = await getDatasetInfo(sessionId);
        setDatasetInfo(info);

        // Auto-select first date and numeric columns if available
        if (info.date_columns.length > 0) {
          setSelectedDateColumn(info.date_columns[0]);
        }
        if (info.numeric_columns.length > 0) {
          setSelectedTargetColumn(info.numeric_columns[0]);
        }
      } catch (err) {
        setError("Failed to load dataset information");
      }
    };

    const loadPredictionHistory = async () => {
      try {
        const history = await getSessionPredictions(sessionId);
        setPredictionHistory(history);

        // Check if there's a currently running prediction
        const runningPrediction = history.find(
          (p) => p.status === "running" || p.status === "created",
        );
        if (runningPrediction) {
          setCurrentPredictionId(runningPrediction.prediction_id);
          setRunning(true);
        }
      } catch (err) {
        console.error("Failed to load prediction history:", err);
      }
    };

    loadDatasetInfo();
    loadPredictionHistory();
  }, [sessionId]);

  // Cleanup real-time updates on component unmount
  useEffect(() => {
    return () => {
      if (currentPredictionId) {
        realTimeUpdatesService.stopUpdates(currentPredictionId);
      }
    };
  }, [currentPredictionId]);

  const handleGeneratePredictions = async () => {
    if (!sessionId || !selectedTargetColumn) return;

    setLoading(true);
    setRunning(true);
    setError(null);
    setProgress(0);

    try {
      // Start the prediction (create + execute)
      const predictionResult = await generatePrediction(sessionId, {
        target_column: selectedTargetColumn,
        periods,
        frequency,
        models: selectedModels,
      });

      // Get the prediction_id from the result
      const predictionId = predictionResult.request_id;
      setCurrentPredictionId(predictionId);

      // Set up real-time updates to monitor progress
      const handlePredictionUpdate = (event: PredictionEvent) => {
        console.log("🔄 Prediction update:", event.event, event.data);

        if (event.data.progress_percentage !== undefined) {
          setProgress(event.data.progress_percentage);
        }

        if (event.event === "prediction.completed") {
          setRunning(false);
          setLoading(false);
          setProgress(100);

          // Set the prediction results if available
          if (event.data.results) {
            setPredictions(event.data.results);
          }
        } else if (event.event === "prediction.failed") {
          setRunning(false);
          setLoading(false);
          setError(event.data.error_message || "Prediction failed");
        }
      };

      const handlePredictionError = (error: Error) => {
        console.error("❌ Prediction update error:", error);
        setError("Failed to get real-time updates: " + error.message);
      };

      // Start real-time monitoring using prediction_id
      await realTimeUpdatesService.startUpdates(
        predictionId,
        handlePredictionUpdate,
        handlePredictionError,
      );
    } catch (err) {
      setError("Failed to start prediction: " + (err as Error).message);
      setLoading(false);
      setRunning(false);
    }
  };

  const toggleModel = (model: string) => {
    setSelectedModels((prev) =>
      prev.includes(model) ? prev.filter((m) => m !== model) : [...prev, model],
    );
  };

  if (!datasetInfo) {
    return (
      <Box
        sx={{
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          height: 400,
        }}
      >
        <CircularProgress />
      </Box>
    );
  }

  return (
    <Box sx={{ p: 3 }}>
      <Typography variant="h4" gutterBottom>
        <Timeline sx={{ mr: 1, verticalAlign: "middle" }} />
        Prediction Analysis
      </Typography>
      <Typography variant="subtitle1" color="text.secondary" sx={{ mb: 3 }}>
        Generate forecasts for: {datasetInfo.filename}
      </Typography>

      <Grid container spacing={3}>
        {/* Configuration Panel */}
        <Grid size={{ xs: 12, md: 4 }}>
          <Card>
            <CardContent>
              <Typography
                variant="h6"
                gutterBottom
                sx={{ display: "flex", alignItems: "center", mb: 3 }}
              >
                <Psychology sx={{ mr: 1 }} />
                Prediction Configuration
              </Typography>

              <Stack spacing={3}>
                {/* Date Column Selection */}
                <Box>
                  <Box sx={{ display: "flex", alignItems: "center", mb: 1 }}>
                    <CalendarToday
                      sx={{ mr: 1, fontSize: 18, color: "text.secondary" }}
                    />
                    <Typography variant="subtitle1" fontWeight="bold">
                      Date Column
                    </Typography>
                    <Tooltip title="Select the column containing dates/timestamps for time series analysis">
                      <IconButton size="small" sx={{ ml: 0.5 }}>
                        <Info fontSize="small" />
                      </IconButton>
                    </Tooltip>
                  </Box>
                  <FormControl fullWidth>
                    <Select
                      value={selectedDateColumn}
                      onChange={(e) => setSelectedDateColumn(e.target.value)}
                      displayEmpty
                    >
                      {datasetInfo.date_columns.map((col) => (
                        <MenuItem key={col} value={col}>
                          {col}
                        </MenuItem>
                      ))}
                    </Select>
                  </FormControl>
                </Box>

                {/* Target Column Selection */}
                <Box>
                  <Box sx={{ display: "flex", alignItems: "center", mb: 1 }}>
                    <TrendingDown
                      sx={{ mr: 1, fontSize: 18, color: "text.secondary" }}
                    />
                    <Typography variant="subtitle1" fontWeight="bold">
                      Target Column
                    </Typography>
                    <Tooltip title="Choose the numeric column you want to predict (e.g., sales, revenue, visitors)">
                      <IconButton size="small" sx={{ ml: 0.5 }}>
                        <Info fontSize="small" />
                      </IconButton>
                    </Tooltip>
                  </Box>
                  <FormControl fullWidth>
                    <Select
                      value={selectedTargetColumn}
                      onChange={(e) => setSelectedTargetColumn(e.target.value)}
                      displayEmpty
                    >
                      {datasetInfo.numeric_columns.map((col) => (
                        <MenuItem key={col} value={col}>
                          {col}
                        </MenuItem>
                      ))}
                    </Select>
                  </FormControl>
                </Box>

                {/* Forecast Periods */}
                <Box>
                  <Box sx={{ display: "flex", alignItems: "center", mb: 1 }}>
                    <Schedule
                      sx={{ mr: 1, fontSize: 18, color: "text.secondary" }}
                    />
                    <Typography variant="subtitle1" fontWeight="bold">
                      Forecast Periods
                    </Typography>
                    <Tooltip title="Number of future time periods to predict (1-24). More periods = less accuracy">
                      <IconButton size="small" sx={{ ml: 0.5 }}>
                        <Info fontSize="small" />
                      </IconButton>
                    </Tooltip>
                  </Box>
                  <TextField
                    fullWidth
                    type="number"
                    value={periods}
                    onChange={(e) => setPeriods(Number(e.target.value))}
                    inputProps={{ min: 1, max: 24 }}
                    helperText="How many periods ahead to forecast"
                  />
                </Box>

                {/* Frequency Selection */}
                <Box>
                  <Box sx={{ display: "flex", alignItems: "center", mb: 1 }}>
                    <Timeline
                      sx={{ mr: 1, fontSize: 18, color: "text.secondary" }}
                    />
                    <Typography variant="subtitle1" fontWeight="bold">
                      Time Frequency
                    </Typography>
                    <Tooltip title="Time interval between data points. Should match your data pattern">
                      <IconButton size="small" sx={{ ml: 0.5 }}>
                        <Info fontSize="small" />
                      </IconButton>
                    </Tooltip>
                  </Box>
                  <FormControl fullWidth>
                    <Select
                      value={frequency}
                      onChange={(e) => setFrequency(e.target.value)}
                    >
                      {frequencyOptions.map((opt) => (
                        <MenuItem key={opt.value} value={opt.value}>
                          {opt.label}
                        </MenuItem>
                      ))}
                    </Select>
                  </FormControl>
                </Box>

                {/* Model Selection */}
                <Box>
                  <Box sx={{ display: "flex", alignItems: "center", mb: 1 }}>
                    <Analytics
                      sx={{ mr: 1, fontSize: 18, color: "text.secondary" }}
                    />
                    <Typography variant="subtitle1" fontWeight="bold">
                      Prediction Models
                    </Typography>
                    <Tooltip title="Select one or more ML models to generate predictions. Each model has different strengths">
                      <IconButton size="small" sx={{ ml: 0.5 }}>
                        <Info fontSize="small" />
                      </IconButton>
                    </Tooltip>
                  </Box>
                  <Typography
                    variant="body2"
                    color="text.secondary"
                    sx={{ mb: 1 }}
                  >
                    Click to select models (hover for details):
                  </Typography>
                  <Box sx={{ mb: 2 }}>
                    {availableModels.map((model) => (
                      <Chip
                        key={model}
                        label={model}
                        clickable
                        color={
                          selectedModels.includes(model) ? "primary" : "default"
                        }
                        onClick={() => toggleModel(model)}
                        onMouseEnter={() => setSelectedModelInfo(model)}
                        onMouseLeave={() => setSelectedModelInfo(null)}
                        sx={{
                          mr: 1,
                          mb: 1,
                          backgroundColor: selectedModels.includes(model)
                            ? modelDescriptions[model].color
                            : undefined,
                          color: selectedModels.includes(model)
                            ? "#1565c0"
                            : undefined,
                          border: selectedModels.includes(model)
                            ? "1px solid #bbdefb"
                            : undefined,
                          fontWeight: selectedModels.includes(model)
                            ? "bold"
                            : "normal",
                          "&:hover": {
                            backgroundColor: selectedModels.includes(model)
                              ? modelDescriptions[model].color
                              : "#f5f5f5",
                          },
                        }}
                      />
                    ))}
                  </Box>

                  {selectedModelInfo && (
                    <Alert severity="info" sx={{ mb: 2 }}>
                      <Typography variant="subtitle2" gutterBottom>
                        {modelDescriptions[selectedModelInfo].name}
                      </Typography>
                      <Typography variant="body2" sx={{ mb: 1 }}>
                        {modelDescriptions[selectedModelInfo].description}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        Best for: {modelDescriptions[selectedModelInfo].bestFor}
                      </Typography>
                    </Alert>
                  )}
                </Box>

                {/* Generate Button */}
                <Button
                  fullWidth
                  variant="contained"
                  size="large"
                  startIcon={
                    loading ? <CircularProgress size={16} /> : <TrendingUp />
                  }
                  onClick={handleGeneratePredictions}
                  disabled={
                    loading ||
                    !selectedDateColumn ||
                    !selectedTargetColumn ||
                    selectedModels.length === 0
                  }
                  sx={{ mt: 2, py: 1.5 }}
                >
                  {loading
                    ? "Generating Predictions..."
                    : "Generate Predictions"}
                </Button>
              </Stack>
            </CardContent>
          </Card>
        </Grid>

        {/* Results Panel */}
        <Grid size={{ xs: 12, md: 8 }}>
          {/* Data Preview Table */}
          {datasetInfo &&
            datasetInfo.sample_data &&
            datasetInfo.sample_data.length > 0 && (
              <Card sx={{ mb: 2 }}>
                <CardContent>
                  <Typography
                    variant="h6"
                    gutterBottom
                    sx={{ display: "flex", alignItems: "center" }}
                  >
                    <Analytics sx={{ mr: 1 }} />
                    Dataset Preview
                  </Typography>
                  <Typography
                    variant="body2"
                    color="text.secondary"
                    sx={{ mb: 2 }}
                  >
                    {datasetInfo.rows} rows × {datasetInfo.columns} columns from{" "}
                    {datasetInfo.filename}
                  </Typography>
                  <TableContainer
                    component={Paper}
                    sx={{ maxHeight: 400, overflow: "auto" }}
                  >
                    <Table size="small" stickyHeader>
                      <TableHead>
                        <TableRow>
                          {datasetInfo.column_names.map((column, index) => (
                            <TableCell
                              key={index}
                              sx={{
                                fontWeight: "bold",
                                backgroundColor: "#f5f5f5",
                              }}
                            >
                              <Box
                                sx={{
                                  display: "flex",
                                  alignItems: "center",
                                  gap: 1,
                                }}
                              >
                                {column}
                                {datasetInfo.date_columns.includes(column) && (
                                  <Chip
                                    label="Date"
                                    size="small"
                                    color="primary"
                                    variant="outlined"
                                  />
                                )}
                                {datasetInfo.numeric_columns.includes(
                                  column,
                                ) && (
                                  <Chip
                                    label="Numeric"
                                    size="small"
                                    color="secondary"
                                    variant="outlined"
                                  />
                                )}
                              </Box>
                            </TableCell>
                          ))}
                        </TableRow>
                      </TableHead>
                      <TableBody>
                        {datasetInfo.sample_data
                          .slice(0, 10)
                          .map((row, rowIndex) => (
                            <TableRow key={rowIndex} hover>
                              {datasetInfo.column_names.map(
                                (column, colIndex) => (
                                  <TableCell key={colIndex}>
                                    {datasetInfo.date_columns.includes(column)
                                      ? row[column]
                                        ? new Date(
                                            row[column],
                                          ).toLocaleDateString()
                                        : "Invalid Date"
                                      : row[column]?.toString() || "N/A"}
                                  </TableCell>
                                ),
                              )}
                            </TableRow>
                          ))}
                      </TableBody>
                    </Table>
                  </TableContainer>
                  {datasetInfo.rows > 10 && (
                    <Typography
                      variant="caption"
                      color="text.secondary"
                      sx={{ mt: 1, display: "block" }}
                    >
                      Showing first 10 rows of {datasetInfo.rows} total rows
                    </Typography>
                  )}
                </CardContent>
              </Card>
            )}

          {/* Prediction Status Section */}
          <Card sx={{ mb: 2 }}>
            <CardContent>
              <Typography
                variant="h6"
                gutterBottom
                sx={{ display: "flex", alignItems: "center" }}
              >
                <TrendingUp sx={{ mr: 1 }} />
                Prediction Status
              </Typography>

              {predictionHistory.length === 0 ? (
                <Box
                  sx={{
                    textAlign: "center",
                    py: 3,
                    backgroundColor: "#f8f9fa",
                    borderRadius: 1,
                    border: "2px dashed #dee2e6",
                  }}
                >
                  <AutoGraph sx={{ fontSize: 48, color: "#6c757d", mb: 1 }} />
                  <Typography variant="h6" color="text.secondary" gutterBottom>
                    Ready to Generate Predictions
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    No predictions have been created for this session yet. Use
                    the form above to generate your first prediction.
                  </Typography>
                </Box>
              ) : (
                <Stack spacing={2}>
                  {predictionHistory.map((prediction, index) => (
                    <Card key={prediction.prediction_id} variant="outlined">
                      <CardContent sx={{ pb: 2 }}>
                        <Box
                          sx={{
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "flex-start",
                            mb: 1,
                          }}
                        >
                          <Typography variant="subtitle1" fontWeight="medium">
                            Prediction #{index + 1}
                          </Typography>
                          <Chip
                            label={prediction.status.toUpperCase()}
                            size="small"
                            color={
                              prediction.status === "completed"
                                ? "success"
                                : prediction.status === "running" ||
                                    prediction.status === "created"
                                  ? "primary"
                                  : prediction.status === "failed"
                                    ? "error"
                                    : "default"
                            }
                          />
                        </Box>

                        <Grid container spacing={2} sx={{ mb: 1 }}>
                          <Grid item xs={12} sm={6}>
                            <Typography
                              variant="caption"
                              color="text.secondary"
                            >
                              Prediction ID
                            </Typography>
                            <Typography
                              variant="body2"
                              sx={{ fontFamily: "monospace" }}
                            >
                              {prediction.prediction_id}
                            </Typography>
                          </Grid>
                          <Grid item xs={12} sm={6}>
                            <Typography
                              variant="caption"
                              color="text.secondary"
                            >
                              Created
                            </Typography>
                            <Typography variant="body2">
                              {new Date(prediction.created_at).toLocaleString()}
                            </Typography>
                          </Grid>
                        </Grid>

                        <Grid container spacing={2}>
                          <Grid item xs={12} sm={4}>
                            <Typography
                              variant="caption"
                              color="text.secondary"
                            >
                              Target
                            </Typography>
                            <Typography variant="body2">
                              {prediction.target_column}
                            </Typography>
                          </Grid>
                          <Grid item xs={12} sm={4}>
                            <Typography
                              variant="caption"
                              color="text.secondary"
                            >
                              Periods
                            </Typography>
                            <Typography variant="body2">
                              {prediction.periods}
                            </Typography>
                          </Grid>
                          <Grid item xs={12} sm={4}>
                            <Typography
                              variant="caption"
                              color="text.secondary"
                            >
                              Frequency
                            </Typography>
                            <Typography variant="body2">
                              {prediction.frequency}
                            </Typography>
                          </Grid>
                        </Grid>

                        {prediction.error && (
                          <Alert severity="error" sx={{ mt: 2 }}>
                            <Typography
                              variant="caption"
                              sx={{ fontWeight: "bold" }}
                            >
                              Error: {prediction.error}
                            </Typography>
                          </Alert>
                        )}

                        {prediction.database_error && (
                          <Alert severity="warning" sx={{ mt: 2 }}>
                            <Typography
                              variant="caption"
                              sx={{ fontWeight: "bold" }}
                            >
                              Database Error
                            </Typography>
                            <Typography
                              variant="caption"
                              sx={{ display: "block", mt: 0.5 }}
                            >
                              The prediction job couldn't be saved to the
                              database
                            </Typography>
                          </Alert>
                        )}
                      </CardContent>
                    </Card>
                  ))}
                </Stack>
              )}
            </CardContent>
          </Card>

          {error && (
            <Alert severity="error" sx={{ mb: 2 }}>
              {error}
            </Alert>
          )}

          {predictions && (
            <Card>
              <CardContent>
                <Box
                  sx={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    mb: 2,
                  }}
                >
                  <Typography variant="h6">
                    <Analytics sx={{ mr: 1, verticalAlign: "middle" }} />
                    Prediction Results
                  </Typography>
                  <Button
                    variant="outlined"
                    size="small"
                    onClick={() => setShowOriginalData(!showOriginalData)}
                  >
                    {showOriginalData ? "Hide" : "Show"} Original Data
                  </Button>
                </Box>

                {/* Show original data if requested */}
                {showOriginalData && datasetInfo && (
                  <Card sx={{ mb: 2, backgroundColor: "#fafafa" }}>
                    <CardContent>
                      <Typography variant="subtitle1" gutterBottom>
                        Original Data (Last 10 rows)
                      </Typography>
                      <TableContainer component={Paper} sx={{ maxHeight: 300 }}>
                        <Table size="small">
                          <TableHead>
                            <TableRow>
                              <TableCell>{selectedDateColumn}</TableCell>
                              <TableCell>{selectedTargetColumn}</TableCell>
                            </TableRow>
                          </TableHead>
                          <TableBody>
                            {datasetInfo.sample_data
                              .slice(-10)
                              .map((row, index) => (
                                <TableRow key={index}>
                                  <TableCell>
                                    {row[selectedDateColumn]
                                      ? new Date(
                                          row[selectedDateColumn],
                                        ).toLocaleDateString()
                                      : "Invalid Date"}
                                  </TableCell>
                                  <TableCell>
                                    <Typography
                                      variant="body2"
                                      fontWeight="bold"
                                    >
                                      {Math.round(
                                        row[selectedTargetColumn] || 0,
                                      )}
                                    </Typography>
                                  </TableCell>
                                </TableRow>
                              ))}
                          </TableBody>
                        </Table>
                      </TableContainer>
                    </CardContent>
                  </Card>
                )}

                {/* Show any model failures */}
                {selectedModels.length > predictions.predictions.length && (
                  <Alert severity="warning" sx={{ mb: 2 }}>
                    <Typography variant="subtitle2" gutterBottom>
                      Some models failed to generate predictions:
                    </Typography>
                    <Typography variant="body2">
                      {selectedModels
                        .filter(
                          (model) =>
                            !predictions.predictions.some(
                              (pred) => pred.model_name === model,
                            ),
                        )
                        .map((failedModel) => (
                          <span
                            key={failedModel}
                            style={{ marginRight: "8px" }}
                          >
                            <Chip
                              label={failedModel}
                              size="small"
                              color="error"
                              sx={{ mr: 1 }}
                            />
                            {failedModel === "SARIMA"
                              ? "Insufficient data or inappropriate parameters"
                              : "Model error"}
                          </span>
                        ))}
                    </Typography>
                  </Alert>
                )}

                <TableContainer component={Paper}>
                  <Table>
                    <TableHead>
                      <TableRow>
                        <TableCell>Model</TableCell>
                        <TableCell>Period</TableCell>
                        <TableCell>Date</TableCell>
                        <TableCell>Predicted Value</TableCell>
                        <TableCell>Confidence</TableCell>
                        <TableCell>Status</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {predictions.predictions.map((pred) =>
                        pred.values.map((value, valueIndex) => (
                          <TableRow key={`${pred.model_name}-${valueIndex}`}>
                            <TableCell>
                              {valueIndex === 0 && (
                                <Chip
                                  label={pred.model_name}
                                  size="small"
                                  sx={{
                                    backgroundColor:
                                      modelDescriptions[pred.model_name]
                                        ?.color || "#e3f2fd",
                                    color: "#1565c0",
                                    border: "1px solid #bbdefb",
                                    fontWeight: "bold",
                                  }}
                                />
                              )}
                            </TableCell>
                            <TableCell>
                              <Typography
                                variant="body2"
                                color="text.secondary"
                              >
                                Period {valueIndex + 1}
                              </Typography>
                            </TableCell>
                            <TableCell>
                              <Typography variant="body2" fontWeight="medium">
                                {pred.dates[valueIndex]
                                  ? new Date(
                                      pred.dates[valueIndex],
                                    ).toLocaleDateString()
                                  : "Invalid Date"}
                              </Typography>
                            </TableCell>
                            <TableCell>
                              <Typography
                                variant="body2"
                                fontWeight="bold"
                                color={
                                  value < 0 ? "error.main" : "text.primary"
                                }
                              >
                                {Math.round(
                                  Math.max(0, value),
                                ).toLocaleString()}
                                {value < 0 && (
                                  <Typography
                                    component="span"
                                    variant="caption"
                                    color="error"
                                    sx={{ ml: 1 }}
                                  >
                                    (Clamped from {Math.round(value)})
                                  </Typography>
                                )}
                              </Typography>
                            </TableCell>
                            <TableCell>
                              {valueIndex === 0 && (
                                <Typography
                                  variant="body2"
                                  color={
                                    pred.confidence_score > 0.7
                                      ? "success.main"
                                      : pred.confidence_score > 0.5
                                        ? "warning.main"
                                        : "error.main"
                                  }
                                  fontWeight="bold"
                                >
                                  {Math.round(pred.confidence_score * 100)}%
                                </Typography>
                              )}
                            </TableCell>
                            <TableCell>
                              {valueIndex === 0 && (
                                <Chip
                                  label="Completed"
                                  size="small"
                                  sx={{
                                    backgroundColor: "#e8f5e8",
                                    color: "#2e7d32",
                                    border: "1px solid #c8e6c9",
                                  }}
                                />
                              )}
                            </TableCell>
                          </TableRow>
                        )),
                      )}

                      {/* Ensemble Results */}
                      {predictions.ensemble && (
                        <>
                          <TableRow sx={{ backgroundColor: "#f5f5f5" }}>
                            <TableCell colSpan={6}>
                              <Typography
                                variant="subtitle2"
                                color="primary.main"
                                fontWeight="bold"
                              >
                                Ensemble Average (Combined from all models)
                              </Typography>
                            </TableCell>
                          </TableRow>
                          {predictions.ensemble.values.map(
                            (value, valueIndex) => (
                              <TableRow
                                key={`ensemble-${valueIndex}`}
                                sx={{ backgroundColor: "#fafafa" }}
                              >
                                <TableCell>
                                  {valueIndex === 0 && (
                                    <Chip
                                      label="Ensemble"
                                      size="small"
                                      sx={{
                                        backgroundColor: "#e1f5fe",
                                        color: "#0277bd",
                                        border: "1px solid #b3e5fc",
                                        fontWeight: "bold",
                                      }}
                                    />
                                  )}
                                </TableCell>
                                <TableCell>
                                  <Typography
                                    variant="body2"
                                    color="text.secondary"
                                  >
                                    Period {valueIndex + 1}
                                  </Typography>
                                </TableCell>
                                <TableCell>
                                  <Typography
                                    variant="body2"
                                    fontWeight="medium"
                                  >
                                    {predictions.ensemble!.dates[valueIndex]
                                      ? new Date(
                                          predictions.ensemble!.dates[
                                            valueIndex
                                          ],
                                        ).toLocaleDateString()
                                      : "Invalid Date"}
                                  </Typography>
                                </TableCell>
                                <TableCell>
                                  <Typography
                                    variant="body2"
                                    fontWeight="bold"
                                    color={
                                      value < 0 ? "error.main" : "primary.main"
                                    }
                                  >
                                    {Math.round(
                                      Math.max(0, value),
                                    ).toLocaleString()}
                                    {value < 0 && (
                                      <Typography
                                        component="span"
                                        variant="caption"
                                        color="error"
                                        sx={{ ml: 1 }}
                                      >
                                        (Clamped from {Math.round(value)})
                                      </Typography>
                                    )}
                                  </Typography>
                                </TableCell>
                                <TableCell>
                                  {valueIndex === 0 && (
                                    <Typography
                                      variant="body2"
                                      color="primary.main"
                                      fontWeight="bold"
                                    >
                                      {Math.round(
                                        predictions.ensemble!.confidence_score *
                                          100,
                                      )}
                                      %
                                    </Typography>
                                  )}
                                </TableCell>
                                <TableCell>
                                  {valueIndex === 0 && (
                                    <Chip
                                      label="Combined"
                                      size="small"
                                      sx={{
                                        backgroundColor: "#e1f5fe",
                                        color: "#0277bd",
                                        border: "1px solid #b3e5fc",
                                      }}
                                    />
                                  )}
                                </TableCell>
                              </TableRow>
                            ),
                          )}
                        </>
                      )}
                    </TableBody>
                  </Table>
                </TableContainer>

                {/* Model Performance Summary */}
                <Box sx={{ mt: 2 }}>
                  <Typography variant="subtitle2" gutterBottom>
                    Model Performance Summary:
                  </Typography>
                  <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1 }}>
                    {predictions.predictions.map((pred) => (
                      <Chip
                        key={pred.model_name}
                        label={`${pred.model_name}: ${Math.round(pred.confidence_score * 100)}%`}
                        size="small"
                        sx={{
                          backgroundColor:
                            modelDescriptions[pred.model_name]?.color ||
                            "#e3f2fd",
                          color: "#1565c0",
                          border: "1px solid #bbdefb",
                          fontWeight: "bold",
                        }}
                      />
                    ))}
                  </Box>
                </Box>
              </CardContent>
            </Card>
          )}

          {!predictions && !loading && (
            <Card>
              <CardContent sx={{ textAlign: "center", py: 6 }}>
                <AutoGraph
                  sx={{ fontSize: 64, color: "primary.main", mb: 2 }}
                />
                <Typography variant="h6" gutterBottom>
                  Ready to Generate Predictions
                </Typography>
                <Typography variant="body1" color="text.secondary">
                  Configure your prediction parameters and click "Generate
                  Predictions" to see forecasts.
                </Typography>
              </CardContent>
            </Card>
          )}
        </Grid>
      </Grid>
    </Box>
  );
};

export default PredictionAnalysis;
