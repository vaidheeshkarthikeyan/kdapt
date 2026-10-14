import React, { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  getQuestionById,
  createPredictionFromQuestion,
  getPredictionStatus,
  QuestionData,
} from "../services/api";
import {
  realTimeUpdatesService,
  PredictionEvent,
} from "../services/webhookService";
import {
  Box,
  Card,
  CardContent,
  Typography,
  Button,
  Paper,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  TextField,
  Slider,
  Switch,
  FormControlLabel,
  Alert,
  Stepper,
  Step,
  StepLabel,
  StepContent,
  LinearProgress,
  Chip,
  Divider,
  CircularProgress,
} from "@mui/material";
import {
  ArrowBack,
  PlayArrow,
  Settings,
  TrendingUp,
  Timeline,
  Psychology,
  CheckCircle,
  Speed,
} from "@mui/icons-material";

const PredictionRunner: React.FC = () => {
  const { questionId } = useParams<{ questionId: string }>();
  const navigate = useNavigate();

  const [questionData, setQuestionData] = useState<QuestionData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeStep, setActiveStep] = useState(0);
  const [selectedModels, setSelectedModels] = useState<string[]>([
    "sarima",
    "prophet",
  ]);
  const [periods, setPeriods] = useState(30);
  const [frequency, setFrequency] = useState("daily");
  const [confidence, setConfidence] = useState(95);
  const [useSeasonality, setUseSeasonality] = useState(true);
  const [useTrend, setUseTrend] = useState(true);
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState(0);
  const [sessionId, setSessionId] = useState<string | null>(null);

  const models = [
    {
      id: "sarima",
      name: "SARIMA",
      description: "Statistical model excellent for seasonal time series",
      speed: "Fast",
      accuracy: "High",
      recommended: true,
    },
    {
      id: "prophet",
      name: "Prophet",
      description: "Facebook's forecasting tool, handles holidays and trends",
      speed: "Medium",
      accuracy: "High",
      recommended: true,
    },
    {
      id: "lstm",
      name: "LSTM",
      description: "Deep learning model for complex patterns",
      speed: "Slow",
      accuracy: "Very High",
      recommended: false,
    },
    {
      id: "xgboost",
      name: "XGBoost",
      description: "Gradient boosting for feature-rich predictions",
      speed: "Medium",
      accuracy: "High",
      recommended: false,
    },
  ];

  const steps = [
    "Select Models",
    "Configure Parameters",
    "Review & Run",
    "Results",
  ];

  useEffect(() => {
    loadQuestionData();
  }, [questionId]);

  // Cleanup real-time updates on component unmount
  useEffect(() => {
    return () => {
      if (sessionId) {
        realTimeUpdatesService.stopUpdates(sessionId);
      }
    };
  }, [sessionId]);

  const loadQuestionData = async () => {
    setLoading(true);
    setError(null);
    try {
      if (!questionId) {
        throw new Error("Question ID is required");
      }

      const question = await getQuestionById(parseInt(questionId));
      setQuestionData(question);

      // Initialize from question config
      if (question.prediction_config?.default_periods) {
        setPeriods(question.prediction_config.default_periods);
      }
      if (question.prediction_config?.frequency) {
        setFrequency(question.prediction_config.frequency);
      }
      if (question.prediction_config?.suggested_models) {
        setSelectedModels(question.prediction_config.suggested_models);
      }

      setLoading(false);
    } catch (err: any) {
      setError(
        `Failed to load question data: ${err.message || "Unknown error"}`,
      );
      setLoading(false);
    }
  };

  const handleModelToggle = (modelId: string) => {
    setSelectedModels((prev) =>
      prev.includes(modelId)
        ? prev.filter((id) => id !== modelId)
        : [...prev, modelId],
    );
  };

  const runPrediction = async () => {
    setRunning(true);
    setActiveStep(3);
    setProgress(0);
    setError(null);

    try {
      if (!questionData) {
        throw new Error("Question data not available");
      }

      // Create prediction request
      const result = await createPredictionFromQuestion(questionData.id, {
        models: selectedModels,
        periods: periods,
        frequency: frequency,
      });

      setSessionId(result.session_id);

      // Set up real-time updates using the new service
      const handlePredictionUpdate = (event: PredictionEvent) => {
        console.log("🔄 Prediction update received:", event.event, event.data);

        // Update progress
        if (event.data.progress_percentage !== undefined) {
          setProgress(event.data.progress_percentage);
        }

        // Handle completion or failure
        if (event.event === "prediction.completed") {
          setRunning(false);
          setProgress(100);
          console.log("✅ Prediction completed! Navigating to results...");
          // Navigate to results after completion
          setTimeout(() => {
            navigate(`/analysis/${result.session_id}`);
          }, 1000);
        } else if (event.event === "prediction.failed") {
          setRunning(false);
          setError(
            `Prediction failed: ${event.data.error_message || "Unknown error"}`,
          );
        } else if (event.event === "prediction.started") {
          console.log("🚀 Prediction started!");
        }
      };

      const handlePredictionError = (error: Error) => {
        console.error("❌ Real-time updates error:", error);
        setError(`Failed to get prediction updates: ${error.message}`);
        setRunning(false);
      };

      // Start real-time updates
      await realTimeUpdatesService.startUpdates(
        result.session_id,
        handlePredictionUpdate,
        handlePredictionError,
      );

      // Set a timeout to stop updates after 10 minutes
      setTimeout(() => {
        realTimeUpdatesService.stopUpdates(result.session_id);
        if (running) {
          setRunning(false);
          setError("Prediction timed out after 10 minutes");
        }
      }, 600000);
    } catch (err: any) {
      setError(`Failed to start prediction: ${err.message || "Unknown error"}`);
      setRunning(false);
    }
  };

  const getSpeedColor = (speed: string) => {
    switch (speed) {
      case "Fast":
        return "success";
      case "Medium":
        return "warning";
      case "Slow":
        return "error";
      default:
        return "default";
    }
  };

  if (loading) {
    return (
      <Box
        sx={{
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          height: "50vh",
        }}
      >
        <CircularProgress size={60} />
      </Box>
    );
  }

  if (!questionData) {
    return (
      <Box sx={{ p: 3 }}>
        <Alert severity="error">Question not found</Alert>
      </Box>
    );
  }

  return (
    <Box sx={{ p: 3 }}>
      {/* Header */}
      <Box sx={{ mb: 3, display: "flex", alignItems: "center", gap: 2 }}>
        <Button
          startIcon={<ArrowBack />}
          onClick={() => navigate(`/questions/${questionId}`)}
          variant="outlined"
        >
          Back to Question
        </Button>
        <Typography variant="h4" sx={{ flex: 1 }}>
          Prediction Configuration
        </Typography>
      </Box>

      {/* Error Display */}
      {error && (
        <Alert severity="error" sx={{ mb: 3 }} onClose={() => setError(null)}>
          {error}
        </Alert>
      )}

      {/* Question Context */}
      <Paper sx={{ p: 3, mb: 3, bgcolor: "primary.main", color: "white" }}>
        <Typography variant="h6" gutterBottom>
          Generating Predictions For:
        </Typography>
        <Typography variant="h5" sx={{ fontStyle: "italic" }}>
          "{questionData.suggested_prediction_question}"
        </Typography>
        <Box sx={{ mt: 2, display: "flex", gap: 2 }}>
          <Chip
            label={`Confidence: ${(questionData.confidence_score * 100).toFixed(0)}%`}
            color="warning"
          />
          <Chip label={`Status: ${questionData.status}`} color="warning" />
          <Chip label={`Source: ${questionData.source_type}`} color="warning" />
        </Box>
      </Paper>

      <div style={{ display: "flex", flexWrap: "wrap", gap: "24px" }}>
        {/* Configuration Stepper */}
        <div style={{ width: "33.33%", padding: "8px" }}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Configuration Steps
              </Typography>
              <Stepper activeStep={activeStep} orientation="vertical">
                {steps.map((label, index) => (
                  <Step key={label}>
                    <StepLabel
                      onClick={() => !running && setActiveStep(index)}
                      sx={{ cursor: running ? "default" : "pointer" }}
                    >
                      {label}
                    </StepLabel>
                    <StepContent>
                      <Typography variant="body2" color="text.secondary">
                        {index === 0 && "Choose prediction models"}
                        {index === 1 && "Set forecast parameters"}
                        {index === 2 && "Review and start prediction"}
                        {index === 3 && "View prediction results"}
                      </Typography>
                    </StepContent>
                  </Step>
                ))}
              </Stepper>
            </CardContent>
          </Card>
        </div>

        {/* Configuration Content */}
        <div style={{ width: "66.67%", padding: "8px" }}>
          {/* Step 1: Model Selection */}
          {activeStep === 0 && (
            <Card>
              <CardContent>
                <Typography variant="h5" gutterBottom>
                  <Psychology sx={{ mr: 1, verticalAlign: "middle" }} />
                  Select Prediction Models
                </Typography>
                <Typography
                  variant="body2"
                  color="text.secondary"
                  sx={{ mb: 3 }}
                >
                  Choose one or more models. Running multiple models allows
                  comparison and ensemble predictions.
                </Typography>

                <div style={{ display: "flex", flexWrap: "wrap", gap: "16px" }}>
                  {models.map((model) => (
                    <div
                      style={{ width: "50%", padding: "8px" }}
                      key={model.id}
                    >
                      <Card
                        variant="outlined"
                        sx={{
                          cursor: "pointer",
                          border: selectedModels.includes(model.id) ? 2 : 1,
                          borderColor: selectedModels.includes(model.id)
                            ? "primary.main"
                            : "divider",
                          bgcolor: selectedModels.includes(model.id)
                            ? "primary.50"
                            : "background.paper",
                          "&:hover": { boxShadow: 2 },
                        }}
                        onClick={() => handleModelToggle(model.id)}
                      >
                        <CardContent>
                          <Box
                            sx={{
                              display: "flex",
                              justifyContent: "space-between",
                              alignItems: "center",
                              mb: 1,
                            }}
                          >
                            <Typography variant="h6">
                              {model.name}
                              {model.recommended && (
                                <Chip
                                  label="Recommended"
                                  size="small"
                                  color="success"
                                  sx={{ ml: 1 }}
                                />
                              )}
                            </Typography>
                            {selectedModels.includes(model.id) && (
                              <CheckCircle color="primary" />
                            )}
                          </Box>
                          <Typography
                            variant="body2"
                            color="text.secondary"
                            sx={{ mb: 2 }}
                          >
                            {model.description}
                          </Typography>
                          <Box sx={{ display: "flex", gap: 1 }}>
                            <Chip
                              label={`Speed: ${model.speed}`}
                              size="small"
                              color={getSpeedColor(model.speed) as any}
                            />
                            <Chip
                              label={`Accuracy: ${model.accuracy}`}
                              size="small"
                              color="info"
                            />
                          </Box>
                        </CardContent>
                      </Card>
                    </div>
                  ))}
                </div>

                <Box
                  sx={{ mt: 3, display: "flex", justifyContent: "flex-end" }}
                >
                  <Button
                    variant="contained"
                    onClick={() => setActiveStep(1)}
                    disabled={selectedModels.length === 0}
                  >
                    Next: Configure Parameters
                  </Button>
                </Box>
              </CardContent>
            </Card>
          )}

          {/* Step 2: Parameters */}
          {activeStep === 1 && (
            <Card>
              <CardContent>
                <Typography variant="h5" gutterBottom>
                  <Settings sx={{ mr: 1, verticalAlign: "middle" }} />
                  Configure Parameters
                </Typography>
                <Typography
                  variant="body2"
                  color="text.secondary"
                  sx={{ mb: 3 }}
                >
                  Fine-tune the prediction parameters based on your needs.
                </Typography>

                <div style={{ display: "flex", flexWrap: "wrap", gap: "24px" }}>
                  <div style={{ width: "50%", padding: "8px" }}>
                    <TextField
                      fullWidth
                      label="Prediction Periods"
                      type="number"
                      value={periods}
                      onChange={(e) => setPeriods(parseInt(e.target.value))}
                      helperText="Number of future periods to predict"
                    />
                  </div>

                  <div style={{ width: "50%", padding: "8px" }}>
                    <FormControl fullWidth>
                      <InputLabel>Frequency</InputLabel>
                      <Select
                        value={frequency}
                        onChange={(e) => setFrequency(e.target.value)}
                      >
                        <MenuItem value="daily">Daily</MenuItem>
                        <MenuItem value="weekly">Weekly</MenuItem>
                        <MenuItem value="monthly">Monthly</MenuItem>
                        <MenuItem value="quarterly">Quarterly</MenuItem>
                      </Select>
                    </FormControl>
                  </div>

                  <div style={{ width: "100%", padding: "8px" }}>
                    <Typography gutterBottom>
                      Confidence Interval: {confidence}%
                    </Typography>
                    <Slider
                      value={confidence}
                      onChange={(_, value) => setConfidence(value as number)}
                      min={80}
                      max={99}
                      step={5}
                      marks={[
                        { value: 80, label: "80%" },
                        { value: 90, label: "90%" },
                        { value: 95, label: "95%" },
                        { value: 99, label: "99%" },
                      ]}
                    />
                  </div>

                  <div style={{ width: "50%", padding: "8px" }}>
                    <FormControlLabel
                      control={
                        <Switch
                          checked={useSeasonality}
                          onChange={(e) => setUseSeasonality(e.target.checked)}
                        />
                      }
                      label="Include Seasonality"
                    />
                  </div>

                  <div style={{ width: "50%", padding: "8px" }}>
                    <FormControlLabel
                      control={
                        <Switch
                          checked={useTrend}
                          onChange={(e) => setUseTrend(e.target.checked)}
                        />
                      }
                      label="Include Trend Analysis"
                    />
                  </div>
                </div>

                <Box
                  sx={{
                    mt: 3,
                    display: "flex",
                    justifyContent: "space-between",
                  }}
                >
                  <Button onClick={() => setActiveStep(0)}>Back</Button>
                  <Button variant="contained" onClick={() => setActiveStep(2)}>
                    Next: Review
                  </Button>
                </Box>
              </CardContent>
            </Card>
          )}

          {/* Step 3: Review */}
          {activeStep === 2 && (
            <Card>
              <CardContent>
                <Typography variant="h5" gutterBottom>
                  <TrendingUp sx={{ mr: 1, verticalAlign: "middle" }} />
                  Review Configuration
                </Typography>
                <Typography
                  variant="body2"
                  color="text.secondary"
                  sx={{ mb: 3 }}
                >
                  Review your settings before running the prediction.
                </Typography>

                <div style={{ display: "flex", flexWrap: "wrap", gap: "24px" }}>
                  <div style={{ width: "100%", padding: "8px" }}>
                    <Paper variant="outlined" sx={{ p: 2 }}>
                      <Typography variant="subtitle1" gutterBottom>
                        Selected Models ({selectedModels.length})
                      </Typography>
                      <Box sx={{ display: "flex", gap: 1, flexWrap: "wrap" }}>
                        {selectedModels.map((modelId) => {
                          const model = models.find((m) => m.id === modelId);
                          return (
                            <Chip
                              key={modelId}
                              label={model?.name}
                              color="primary"
                              variant="outlined"
                            />
                          );
                        })}
                      </Box>
                    </Paper>
                  </div>

                  <div style={{ width: "50%", padding: "8px" }}>
                    <Paper variant="outlined" sx={{ p: 2 }}>
                      <Typography variant="subtitle1" gutterBottom>
                        Forecast Settings
                      </Typography>
                      <Typography variant="body2">
                        Periods: {periods} {frequency}
                      </Typography>
                      <Typography variant="body2">
                        Confidence: {confidence}%
                      </Typography>
                    </Paper>
                  </div>

                  <div style={{ width: "50%", padding: "8px" }}>
                    <Paper variant="outlined" sx={{ p: 2 }}>
                      <Typography variant="subtitle1" gutterBottom>
                        Advanced Options
                      </Typography>
                      <Typography variant="body2">
                        Seasonality: {useSeasonality ? "Enabled" : "Disabled"}
                      </Typography>
                      <Typography variant="body2">
                        Trend Analysis: {useTrend ? "Enabled" : "Disabled"}
                      </Typography>
                    </Paper>
                  </div>
                </div>

                <Alert severity="info" sx={{ mt: 3 }}>
                  <strong>Estimated Runtime:</strong> 2-5 minutes depending on
                  selected models
                </Alert>

                <Box
                  sx={{
                    mt: 3,
                    display: "flex",
                    justifyContent: "space-between",
                  }}
                >
                  <Button onClick={() => setActiveStep(1)}>Back</Button>
                  <Button
                    variant="contained"
                    size="large"
                    startIcon={<PlayArrow />}
                    onClick={runPrediction}
                  >
                    Start Prediction
                  </Button>
                </Box>
              </CardContent>
            </Card>
          )}

          {/* Step 4: Running */}
          {activeStep === 3 && (
            <Card>
              <CardContent>
                <Typography variant="h5" gutterBottom>
                  <Timeline sx={{ mr: 1, verticalAlign: "middle" }} />
                  Generating Predictions
                </Typography>

                {running ? (
                  <>
                    <Typography
                      variant="body2"
                      color="text.secondary"
                      sx={{ mb: 3 }}
                    >
                      Please wait while we generate your predictions...
                    </Typography>

                    <Box sx={{ mb: 3 }}>
                      <Typography variant="body2" gutterBottom>
                        Progress: {progress}%
                      </Typography>
                      <LinearProgress variant="determinate" value={progress} />
                    </Box>

                    <Paper variant="outlined" sx={{ p: 2 }}>
                      <Box
                        sx={{
                          display: "flex",
                          alignItems: "center",
                          gap: 1,
                          mb: 1,
                        }}
                      >
                        <Speed color="primary" />
                        <Typography variant="body2" sx={{ fontWeight: "bold" }}>
                          Real-time Progress Updates
                        </Typography>
                        {realTimeUpdatesService.isActive(sessionId || "") && (
                          <Chip label="Live" color="success" size="small" />
                        )}
                      </Box>
                      <Typography variant="body2">
                        {progress < 30 &&
                          "📊 Preprocessing data and checking patterns..."}
                        {progress >= 30 &&
                          progress < 60 &&
                          "🧠 Training prediction models..."}
                        {progress >= 60 &&
                          progress < 90 &&
                          "🔮 Generating forecasts and confidence intervals..."}
                        {progress >= 90 &&
                          "✨ Finalizing results and preparing visualization..."}
                      </Typography>
                    </Paper>
                  </>
                ) : (
                  <Alert severity="success">
                    <Typography variant="h6">Prediction Complete!</Typography>
                    <Typography>
                      Your predictions have been generated successfully.
                      Redirecting to results...
                    </Typography>
                  </Alert>
                )}
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </Box>
  );
};

export default PredictionRunner;
