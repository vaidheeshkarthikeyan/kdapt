import React, { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  getQuestionById,
  getOriginalQuestionById,
  getQuestionData,
  createPredictionFromQuestion,
  createPredictionSessionFromQuestion,
  getPredictionStatus,
  getQuestionWrenaiData,
  QuestionData,
  OriginalQuestion,
  WrenAIData,
} from "../services/api";
import {
  Box,
  Card,
  CardContent,
  Typography,
  Button,
  Paper,
  Chip,
  Divider,
  Alert,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  TextField,
  LinearProgress,
  CircularProgress,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Grid,
} from "@mui/material";
import {
  ArrowBack,
  Code,
  TrendingUp,
  Psychology,
  DataObject,
  Settings,
  PlayArrow,
  ExpandMore,
  CheckCircle,
  Timeline,
  Assessment,
  Refresh as RefreshIcon,
  History as HistoryIcon,
} from "@mui/icons-material";

interface PredictionSession {
  session_id: string;
  status: string;
  progress_percentage?: number;
  started_at: string;
  completed_at?: string;
  prediction_results?: any;
}

const QuestionDetail: React.FC = () => {
  const { questionId } = useParams<{ questionId: string }>();
  const navigate = useNavigate();

  const [questionData, setQuestionData] = useState<QuestionData | null>(null);
  const [originalQuestion, setOriginalQuestion] =
    useState<OriginalQuestion | null>(null);
  const [predictionSessions, setPredictionSessions] = useState<
    PredictionSession[]
  >([]);
  const [actualData, setActualData] = useState<any[] | null>(null);
  const [dataColumns, setDataColumns] = useState<string[]>([]);
  const [dataCount, setDataCount] = useState<number>(0);
  const [loading, setLoading] = useState(true);
  const [loadingData, setLoadingData] = useState(false);
  const [wrenaiData, setWrenaiData] = useState<WrenAIData | null>(null);
  const [loadingWrenaiData, setLoadingWrenaiData] = useState(false);
  const [predictionDialogOpen, setPredictionDialogOpen] = useState(false);
  const [selectedModels, setSelectedModels] = useState<string[]>([
    "sarima",
    "prophet",
  ]);
  const [periods, setPeriods] = useState(30);
  const [frequency, setFrequency] = useState("daily");
  const [runningPrediction, setRunningPrediction] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [creatingSession, setCreatingSession] = useState(false);
  const [refreshData, setRefreshData] = useState(false);

  useEffect(() => {
    loadQuestionData();
  }, [questionId]);

  useEffect(() => {
    if (refreshData) {
      loadQuestionData();
      setRefreshData(false);
    }
  }, [refreshData]);

  const loadQuestionData = async () => {
    setLoading(true);
    setError(null);
    try {
      if (!questionId) {
        throw new Error("Question ID is required");
      }

      const qId = parseInt(questionId);

      // Try to get processed question first
      try {
        const question = await getQuestionById(qId);
        setQuestionData(question);

        // Initialize periods and frequency from prediction config
        if (question.prediction_config?.default_periods) {
          setPeriods(question.prediction_config.default_periods);
        }
        if (question.prediction_config?.frequency) {
          setFrequency(question.prediction_config.frequency);
        }
        if (question.prediction_config?.suggested_models) {
          setSelectedModels(question.prediction_config.suggested_models);
        }
      } catch (processedError) {
        // If processed question not found, try to get original question
        const originalQuestion = await getOriginalQuestionById(qId);
        if (originalQuestion) {
          setOriginalQuestion(originalQuestion);
          // Create a basic QuestionData structure from original question
          const basicQuestionData: QuestionData = {
            id: originalQuestion.id,
            source_question_id: originalQuestion.id.toString(),
            original_question: originalQuestion.question,
            suggested_prediction_question: "",
            confidence_score: 0,
            status: "pending",
            source_type: "wren-ui",
            project_id: originalQuestion.project_id,
            original_sql: originalQuestion.sql,
            prediction_config: null,
            data_analysis: null,
            created_at: originalQuestion.created_at,
            response: originalQuestion.response,
          };
          setQuestionData(basicQuestionData);
        } else {
          throw new Error(
            "Question not found in either processed or original questions",
          );
        }
      }

      setLoading(false);

      // Try to load actual data if we have a question ID
      if (qId) {
        loadActualData(qId);
      }
    } catch (err: any) {
      setError(
        `Failed to load question data: ${err.message || "Unknown error"}`,
      );
      setLoading(false);
    }
  };

  const loadActualData = async (qId: number) => {
    setLoadingData(true);
    try {
      const actualDataResponse = await getQuestionData(qId);
      setActualData(actualDataResponse.data);
      setDataColumns(actualDataResponse.columns);
      setDataCount(actualDataResponse.rows);
    } catch (err: any) {
      // Don't show error for data loading failure - just log it
      console.log("Could not load actual data:", err.message);
    } finally {
      setLoadingData(false);
    }
  };

  const runPrediction = async () => {
    setRunningPrediction(true);
    setPredictionDialogOpen(false);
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

      const newSession: PredictionSession = {
        session_id: result.session_id,
        status: result.status,
        progress_percentage: 0,
        started_at: new Date().toISOString(),
      };

      setPredictionSessions((prev) => [newSession, ...prev]);

      // Poll for status updates
      const pollInterval = setInterval(async () => {
        try {
          const statusUpdate = await getPredictionStatus(result.session_id);

          setPredictionSessions((prev) =>
            prev.map((session) =>
              session.session_id === result.session_id
                ? {
                    ...session,
                    status: statusUpdate.status,
                    progress_percentage: statusUpdate.progress_percentage || 0,
                    prediction_results: statusUpdate.prediction_results,
                    completed_at:
                      statusUpdate.status === "completed"
                        ? new Date().toISOString()
                        : session.completed_at,
                  }
                : session,
            ),
          );

          // Stop polling if completed or failed
          if (
            statusUpdate.status === "completed" ||
            statusUpdate.status === "failed"
          ) {
            clearInterval(pollInterval);
            setRunningPrediction(false);
          }
        } catch (pollError: any) {
          console.error("Error polling prediction status:", pollError);
          clearInterval(pollInterval);
          setRunningPrediction(false);
          setError(`Prediction status polling failed: ${pollError.message}`);
        }
      }, 2000); // Poll every 2 seconds

      // Set a timeout to stop polling after 10 minutes
      setTimeout(() => {
        clearInterval(pollInterval);
        setRunningPrediction(false);
      }, 600000);
    } catch (err: any) {
      setError(
        `Failed to create prediction: ${err.message || "Unknown error"}`,
      );
      setRunningPrediction(false);
    }
  };

  const handleCreatePredictionSession = async (questionId: number) => {
    setCreatingSession(true);
    setError(null);

    try {
      const result = await createPredictionSessionFromQuestion(questionId);

      if (result.success) {
        // Navigate to the prediction page with the new session
        navigate(`/prediction/${result.session_id}`);
      } else {
        throw new Error(
          result.message || "Failed to create prediction session",
        );
      }
    } catch (err: any) {
      console.error("Session creation error:", err);
      setError(`Failed to create prediction session: ${err.message}`);
    } finally {
      setCreatingSession(false);
    }
  };

  const loadWrenaiData = async () => {
    if (!questionId) return;

    setLoadingWrenaiData(true);
    try {
      const qId = parseInt(questionId);
      const data = await getQuestionWrenaiData(qId);
      setWrenaiData(data);
    } catch (err: any) {
      console.error("Failed to load WrenAI data:", err);
      // Don't set error here as this is optional functionality
    } finally {
      setLoadingWrenaiData(false);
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
          onClick={() => navigate("/questions")}
          variant="outlined"
        >
          Back to Questions
        </Button>
        <Typography variant="h4" sx={{ flex: 1 }}>
          Question Details
        </Typography>

        {/* Action Buttons Based on Question Status */}
        <Box sx={{ display: "flex", gap: 2 }}>
          {questionData?.status === "pending" && (
            <Button
              variant="outlined"
              startIcon={<Psychology />}
              onClick={async () => {
                try {
                  const { analyzeSpecificQuestion } =
                    await import("../services/api");
                  await analyzeSpecificQuestion(questionData.id);
                  loadQuestionData(); // Reload to get updated data
                } catch (err: any) {
                  setError(`Failed to analyze question: ${err.message}`);
                }
              }}
            >
              Analyze Question
            </Button>
          )}

          {questionData?.status === "analyzed" &&
            questionData.confidence_score >= 0.7 && (
              <>
                <Button
                  variant="outlined"
                  startIcon={<DataObject />}
                  onClick={() => navigate(`/analysis/${questionData.id}`)}
                >
                  View Analysis
                </Button>
                <Button
                  variant="contained"
                  startIcon={<TrendingUp />}
                  onClick={() => setPredictionDialogOpen(true)}
                  disabled={runningPrediction}
                >
                  Generate Prediction
                </Button>
              </>
            )}

          {questionData?.status === "analyzed" &&
            questionData.confidence_score < 0.7 && (
              <Button
                variant="outlined"
                startIcon={<DataObject />}
                onClick={() => navigate(`/analysis/${questionData.id}`)}
              >
                View Analysis
              </Button>
            )}
        </Box>
      </Box>

      {/* Error Display */}
      {error && (
        <Alert severity="error" sx={{ mb: 3 }} onClose={() => setError(null)}>
          {error}
        </Alert>
      )}

      {/* Quick Action Summary */}
      {questionData && (
        <Alert
          severity={
            questionData.confidence_score >= 0.7
              ? "success"
              : questionData.status === "pending"
                ? "info"
                : "warning"
          }
          sx={{ mb: 3 }}
        >
          <Typography variant="subtitle1" gutterBottom>
            {questionData.status === "pending"
              ? "Ready for Analysis"
              : questionData.confidence_score >= 0.7
                ? "Ready for Prediction"
                : "Analysis Complete - Low Confidence"}
          </Typography>
          <Typography variant="body2">
            {questionData.status === "pending"
              ? "This question has query results available. Click 'Analyze Question' to check if it's suitable for predictions."
              : questionData.confidence_score >= 0.7
                ? `Analysis shows ${(questionData.confidence_score * 100).toFixed(0)}% confidence. You can generate predictions using the recommended models.`
                : `Analysis shows ${(questionData.confidence_score * 100).toFixed(0)}% confidence. This data may not be suitable for accurate predictions.`}
          </Typography>
        </Alert>
      )}

      <div style={{ display: "flex", flexDirection: "column", gap: "24px" }}>
        {/* Original Question */}
        <div style={{ width: "100%" }}>
          <Card>
            <CardContent>
              <Box sx={{ display: "flex", alignItems: "center", mb: 2 }}>
                <Code sx={{ mr: 2, color: "primary.main" }} />
                <Typography variant="h5">Original Question</Typography>
                <Chip
                  label={questionData.status}
                  color="success"
                  size="small"
                  sx={{ ml: "auto" }}
                />
              </Box>

              <Typography variant="h6" sx={{ mb: 2 }}>
                "{questionData.original_question}"
              </Typography>

              <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
                Created: {new Date(questionData.created_at).toLocaleString()} •
                Project ID: {questionData.project_id}
              </Typography>

              <Divider sx={{ my: 2 }} />

              <Typography variant="subtitle1" gutterBottom>
                SQL Query:
              </Typography>
              <Paper sx={{ p: 2, bgcolor: "grey.50", mb: 2 }}>
                <Typography
                  sx={{
                    fontFamily: "monospace",
                    fontSize: "0.9rem",
                    whiteSpace: "pre-wrap",
                  }}
                >
                  {questionData.original_sql}
                </Typography>
              </Paper>

              {loadingData ? (
                <Box
                  sx={{ display: "flex", alignItems: "center", gap: 2, mt: 2 }}
                >
                  <CircularProgress size={24} />
                  <Typography variant="body2" color="text.secondary">
                    Loading actual query results...
                  </Typography>
                </Box>
              ) : actualData && actualData.length > 0 ? (
                <>
                  <Typography
                    variant="subtitle1"
                    gutterBottom
                    sx={{ display: "flex", alignItems: "center", gap: 1 }}
                  >
                    <DataObject sx={{ fontSize: 20 }} />
                    Query Results: {dataCount} rows
                  </Typography>
                  <TableContainer
                    component={Paper}
                    sx={{ maxHeight: 400, mb: 2 }}
                  >
                    <Table size="small" stickyHeader>
                      <TableHead>
                        <TableRow>
                          {dataColumns.map((col) => (
                            <TableCell
                              key={col}
                              sx={{
                                fontWeight: "bold",
                                backgroundColor: "grey.100",
                              }}
                            >
                              {col}
                            </TableCell>
                          ))}
                        </TableRow>
                      </TableHead>
                      <TableBody>
                        {actualData.map((row, index) => (
                          <TableRow key={index} hover>
                            {dataColumns.map((col, i) => (
                              <TableCell key={i}>
                                {typeof row[col] === "number"
                                  ? row[col].toLocaleString()
                                  : String(row[col] || "")}
                              </TableCell>
                            ))}
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </TableContainer>
                  {dataCount > actualData.length && (
                    <Typography variant="caption" color="text.secondary">
                      Showing first {actualData.length} rows of {dataCount}{" "}
                      total rows
                    </Typography>
                  )}
                </>
              ) : questionData.response &&
                (questionData.response as any).summary ? (
                <Box sx={{ mt: 2 }}>
                  <Typography
                    variant="subtitle1"
                    gutterBottom
                    sx={{ display: "flex", alignItems: "center", gap: 1 }}
                  >
                    <DataObject sx={{ fontSize: 20 }} />
                    Query Summary
                  </Typography>
                  <Paper sx={{ p: 2, bgcolor: "grey.50" }}>
                    <Typography variant="body2">
                      {(questionData.response as any).summary}
                    </Typography>
                    {questionData.response.rows > 0 && (
                      <Typography
                        variant="caption"
                        color="text.secondary"
                        sx={{ mt: 1, display: "block" }}
                      >
                        Based on {questionData.response.rows} rows of data
                      </Typography>
                    )}
                  </Paper>
                </Box>
              ) : (
                <Alert severity="info" sx={{ mt: 2 }}>
                  <Typography variant="subtitle2" gutterBottom>
                    No Query Results Available
                  </Typography>
                  This question may not have been executed yet, or the results
                  are not accessible. Please check the original question in
                  Wren-UI.
                </Alert>
              )}

              {/* Enhanced WrenAI Data Section */}
              {(questionData as any).wrenai_data && (
                <Box sx={{ mt: 3 }}>
                  <Typography
                    variant="h6"
                    gutterBottom
                    sx={{ display: "flex", alignItems: "center", gap: 1 }}
                  >
                    <DataObject color="primary" />
                    Live Data from WrenAI
                    <Chip
                      label={`${(questionData as any).wrenai_data.row_count} rows`}
                      size="small"
                      color="success"
                    />
                  </Typography>
                  <Paper sx={{ p: 2, mb: 2, bgcolor: "primary.50" }}>
                    <Typography variant="body2" color="text.secondary">
                      Retrieved from {(questionData as any).wrenai_data.source}{" "}
                      at{" "}
                      {new Date(
                        (questionData as any).wrenai_data.retrieval_timestamp,
                      ).toLocaleString()}
                    </Typography>
                  </Paper>

                  {(questionData as any).wrenai_data.row_count > 0 && (
                    <TableContainer component={Paper} sx={{ maxHeight: 400 }}>
                      <Table stickyHeader>
                        <TableHead>
                          <TableRow>
                            {(questionData as any).wrenai_data.columns.map(
                              (col: string) => (
                                <TableCell
                                  key={col}
                                  sx={{
                                    fontWeight: "bold",
                                    backgroundColor: "primary.50",
                                  }}
                                >
                                  {col}
                                </TableCell>
                              ),
                            )}
                          </TableRow>
                        </TableHead>
                        <TableBody>
                          {(questionData as any).wrenai_data.rows
                            .slice(0, 10)
                            .map((row: any, index: number) => (
                              <TableRow key={index} hover>
                                {(questionData as any).wrenai_data.columns.map(
                                  (col: string, i: number) => (
                                    <TableCell key={i}>
                                      {typeof row[col] === "number"
                                        ? row[col].toLocaleString()
                                        : String(row[col] || "")}
                                    </TableCell>
                                  ),
                                )}
                              </TableRow>
                            ))}
                        </TableBody>
                      </Table>
                    </TableContainer>
                  )}

                  {(questionData as any).wrenai_data.row_count > 10 && (
                    <Typography
                      variant="caption"
                      color="text.secondary"
                      sx={{ mt: 1, display: "block" }}
                    >
                      Showing first 10 rows of{" "}
                      {(questionData as any).wrenai_data.row_count} total rows
                    </Typography>
                  )}

                  {/* Prediction Actions */}
                  {(questionData as any).can_run_prediction && (
                    <Box sx={{ mt: 2 }}>
                      <Alert severity="success" sx={{ mb: 2 }}>
                        <Typography variant="subtitle2" gutterBottom>
                          🎯 Prediction Analysis Available
                        </Typography>
                        This dataset is ready for prediction analysis with{" "}
                        {(questionData as any).wrenai_data.row_count} rows of
                        data.
                      </Alert>

                      <Button
                        variant="contained"
                        color="primary"
                        startIcon={<TrendingUp />}
                        onClick={() =>
                          handleCreatePredictionSession(questionData.id)
                        }
                        disabled={creatingSession}
                        sx={{ mr: 2 }}
                      >
                        {creatingSession
                          ? "Creating Session..."
                          : "Run Prediction Analysis"}
                      </Button>

                      <Button
                        variant="outlined"
                        color="secondary"
                        startIcon={<RefreshIcon />}
                        onClick={() => setRefreshData(true)}
                        disabled={loading}
                      >
                        Refresh Data
                      </Button>
                    </Box>
                  )}
                </Box>
              )}

              {/* Error message when no query is available */}
              {(questionData as any).wrenai_error &&
                !(questionData as any).wrenai_data && (
                  <Box sx={{ mt: 3 }}>
                    <Alert severity="info">
                      <Typography variant="subtitle2" gutterBottom>
                        Data Retrieval Status
                      </Typography>
                      {(questionData as any).wrenai_error}
                    </Alert>
                  </Box>
                )}

              {/* Prediction History Section */}
              {(questionData as any).prediction_history &&
                (questionData as any).prediction_history.length > 0 && (
                  <Box sx={{ mt: 3 }}>
                    <Typography
                      variant="h6"
                      gutterBottom
                      sx={{ display: "flex", alignItems: "center", gap: 1 }}
                    >
                      <HistoryIcon color="secondary" />
                      Prediction History
                    </Typography>
                    <Paper sx={{ p: 2 }}>
                      {(questionData as any).prediction_history.map(
                        (pred: any, index: number) => (
                          <Box
                            key={pred.prediction_id}
                            sx={{
                              p: 2,
                              border: 1,
                              borderColor: "divider",
                              borderRadius: 1,
                              mb:
                                index <
                                (questionData as any).prediction_history
                                  .length -
                                  1
                                  ? 2
                                  : 0,
                            }}
                          >
                            <Grid container spacing={2}>
                              <Grid xs={12} sm={6}>
                                <Typography variant="subtitle2">
                                  Session: {pred.session_id}
                                </Typography>
                                <Typography
                                  variant="body2"
                                  color="text.secondary"
                                >
                                  Created:{" "}
                                  {new Date(pred.created_at).toLocaleString()}
                                </Typography>
                              </Grid>
                              <Grid xs={12} sm={6}>
                                <Chip
                                  label={pred.status}
                                  color={
                                    pred.status === "completed"
                                      ? "success"
                                      : pred.status === "running"
                                        ? "primary"
                                        : "default"
                                  }
                                  size="small"
                                />
                                {pred.progress > 0 && (
                                  <Typography variant="caption" sx={{ ml: 1 }}>
                                    {pred.progress}% complete
                                  </Typography>
                                )}
                              </Grid>
                              <Grid xs={12}>
                                <Typography variant="body2">
                                  Models: {pred.models.join(", ")} | Target:{" "}
                                  {pred.target_column} | Periods: {pred.periods}{" "}
                                  | Frequency: {pred.frequency}
                                </Typography>
                              </Grid>
                            </Grid>
                          </Box>
                        ),
                      )}
                    </Paper>
                  </Box>
                )}
            </CardContent>
          </Card>
        </div>

        {/* Prediction Analysis */}
        {questionData && (
          <div style={{ width: "100%" }}>
            <Card>
              <CardContent>
                {questionData.status === "pending" ? (
                  // Show analysis needed state
                  <Box>
                    <Box sx={{ display: "flex", alignItems: "center", mb: 2 }}>
                      <Psychology sx={{ mr: 2, color: "warning.main" }} />
                      <Typography variant="h5">Prediction Analysis</Typography>
                      <Chip
                        label="Analysis Needed"
                        color="warning"
                        sx={{ ml: "auto" }}
                      />
                    </Box>

                    <Alert severity="info" sx={{ mb: 2 }}>
                      This question needs to be analyzed before predictions can
                      be generated. Click the "Analyze Question" button above to
                      start the analysis process.
                    </Alert>

                    <Typography variant="body2" color="text.secondary">
                      Original question from: {questionData.source_type}
                    </Typography>
                  </Box>
                ) : (
                  // Show analyzed state
                  <Box>
                    <Box sx={{ display: "flex", alignItems: "center", mb: 2 }}>
                      <Psychology sx={{ mr: 2, color: "success.main" }} />
                      <Typography variant="h5">Prediction Analysis</Typography>
                      <Chip
                        label={`${(questionData.confidence_score * 100).toFixed(0)}% confidence`}
                        color={
                          questionData.confidence_score >= 0.7
                            ? "success"
                            : "warning"
                        }
                        sx={{ ml: "auto" }}
                      />
                    </Box>

                    {questionData.suggested_prediction_question && (
                      <Typography
                        variant="h6"
                        sx={{
                          mb: 2,
                          fontStyle: "italic",
                          color: "success.main",
                        }}
                      >
                        "{questionData.suggested_prediction_question}"
                      </Typography>
                    )}

                    <LinearProgress
                      variant="determinate"
                      value={questionData.confidence_score * 100}
                      sx={{ mb: 2 }}
                    />

                    <Typography
                      variant="body2"
                      color="text.secondary"
                      sx={{ mb: 3 }}
                    >
                      Processed:{" "}
                      {new Date(questionData.created_at).toLocaleString()}
                    </Typography>

                    {/* Analysis Details */}
                    {questionData.data_analysis && (
                      <>
                        <Accordion>
                          <AccordionSummary expandIcon={<ExpandMore />}>
                            <Typography variant="subtitle1">
                              Data Analysis
                            </Typography>
                          </AccordionSummary>
                          <AccordionDetails>
                            <Typography variant="body2" sx={{ mb: 2 }}>
                              <strong>Status:</strong> {questionData.status}
                            </Typography>
                            <Typography variant="body2">
                              <strong>Source:</strong>{" "}
                              {questionData.source_type}
                            </Typography>
                          </AccordionDetails>
                        </Accordion>

                        <Accordion>
                          <AccordionSummary expandIcon={<ExpandMore />}>
                            <Typography variant="subtitle1">
                              Recommended Configuration
                            </Typography>
                          </AccordionSummary>
                          <AccordionDetails>
                            <div
                              style={{
                                display: "flex",
                                gap: "16px",
                                marginBottom: "16px",
                              }}
                            >
                              <div style={{ width: "33.33%", padding: "8px" }}>
                                <Typography
                                  variant="body2"
                                  color="text.secondary"
                                >
                                  Models:
                                </Typography>
                                <Typography variant="body2">
                                  {questionData.prediction_config?.suggested_models?.join(
                                    ", ",
                                  ) || "SARIMA, Prophet"}
                                </Typography>
                              </div>
                              <div style={{ width: "33.33%", padding: "8px" }}>
                                <Typography
                                  variant="body2"
                                  color="text.secondary"
                                >
                                  Periods:
                                </Typography>
                                <Typography variant="body2">
                                  {questionData.prediction_config
                                    ?.default_periods || 30}
                                </Typography>
                              </div>
                              <div style={{ width: "33.33%", padding: "8px" }}>
                                <Typography
                                  variant="body2"
                                  color="text.secondary"
                                >
                                  Frequency:
                                </Typography>
                                <Typography variant="body2">
                                  {questionData.prediction_config?.frequency ||
                                    "daily"}
                                </Typography>
                              </div>
                            </div>
                            <Box sx={{ display: "flex", gap: 2, mt: 2 }}>
                              <Button
                                variant="contained"
                                startIcon={<TrendingUp />}
                                onClick={() =>
                                  navigate(`/analysis/${questionData.id}`)
                                }
                                size="small"
                              >
                                View Analysis Session
                              </Button>
                              {questionData.confidence_score >= 0.7 && (
                                <Button
                                  variant="outlined"
                                  startIcon={<PlayArrow />}
                                  onClick={() => setPredictionDialogOpen(true)}
                                  size="small"
                                >
                                  Start Prediction
                                </Button>
                              )}
                            </Box>
                          </AccordionDetails>
                        </Accordion>
                      </>
                    )}
                  </Box>
                )}
              </CardContent>
            </Card>
          </div>
        )}

        {/* Predictions History */}
        <div style={{ width: "100%" }}>
          <Card>
            <CardContent>
              <Box sx={{ display: "flex", alignItems: "center", mb: 2 }}>
                <Timeline sx={{ mr: 2, color: "info.main" }} />
                <Typography variant="h5">Prediction History</Typography>
                <Typography
                  variant="body2"
                  color="text.secondary"
                  sx={{ ml: "auto" }}
                >
                  {predictionSessions.length} sessions
                </Typography>
              </Box>

              {predictionSessions.length === 0 ? (
                <Alert severity="info">
                  No predictions have been generated for this question yet.
                </Alert>
              ) : (
                predictionSessions.map((session) => (
                  <Card
                    key={session.session_id}
                    variant="outlined"
                    sx={{ mb: 2 }}
                  >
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
                          Session: {session.session_id}
                        </Typography>
                        <Chip
                          label={session.status}
                          color={
                            session.status === "completed"
                              ? "success"
                              : session.status === "running" ||
                                  session.status === "processing"
                                ? "warning"
                                : "default"
                          }
                        />
                      </Box>

                      {(session.status === "running" ||
                        session.status === "processing") && (
                        <Box sx={{ mb: 2 }}>
                          <Typography
                            variant="body2"
                            color="text.secondary"
                            gutterBottom
                          >
                            Progress: {session.progress_percentage || 0}%
                          </Typography>
                          <LinearProgress
                            variant="determinate"
                            value={session.progress_percentage || 0}
                          />
                        </Box>
                      )}

                      <Typography variant="body2" color="text.secondary">
                        Started:{" "}
                        {session.started_at
                          ? new Date(session.started_at).toLocaleString()
                          : "Unknown"}
                        {session.completed_at && (
                          <>
                            {" "}
                            • Completed:{" "}
                            {new Date(session.completed_at).toLocaleString()}
                          </>
                        )}
                      </Typography>

                      {session.prediction_results && (
                        <Box sx={{ mt: 2 }}>
                          <Typography variant="subtitle2" gutterBottom>
                            Prediction Results Available
                          </Typography>

                          {/* Quick Results Summary */}
                          {session.prediction_results.predictions && (
                            <Paper sx={{ p: 2, mb: 2, bgcolor: "grey.50" }}>
                              <Typography variant="body2" sx={{ mb: 1 }}>
                                <strong>Models Used:</strong>{" "}
                                {session.prediction_results.predictions
                                  .map((p: any) => p.model_name)
                                  .join(", ")}
                              </Typography>
                              <Typography variant="body2" sx={{ mb: 1 }}>
                                <strong>Forecast Period:</strong>{" "}
                                {session.prediction_results.predictions[0]
                                  ?.dates?.length || 0}{" "}
                                periods
                              </Typography>
                              {session.prediction_results.ensemble && (
                                <Typography variant="body2">
                                  <strong>Ensemble Confidence:</strong>{" "}
                                  {(
                                    session.prediction_results.ensemble
                                      .confidence_score * 100
                                  ).toFixed(1)}
                                  %
                                </Typography>
                              )}
                            </Paper>
                          )}

                          <Box
                            sx={{ display: "flex", gap: 1, flexWrap: "wrap" }}
                          >
                            <Button
                              size="small"
                              variant="contained"
                              startIcon={<Assessment />}
                              onClick={() =>
                                navigate(`/analysis/${session.session_id}`)
                              }
                            >
                              View Full Analysis
                            </Button>
                            <Button
                              size="small"
                              variant="outlined"
                              startIcon={<Timeline />}
                              onClick={() =>
                                navigate(
                                  `/predictions/${session.session_id}/results`,
                                )
                              }
                            >
                              View Charts
                            </Button>
                          </Box>
                        </Box>
                      )}
                    </CardContent>
                  </Card>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Prediction Configuration Dialog */}
      <Dialog
        open={predictionDialogOpen}
        onClose={() => setPredictionDialogOpen(false)}
        maxWidth="sm"
        fullWidth
      >
        <DialogTitle>
          <Box sx={{ display: "flex", alignItems: "center" }}>
            <Settings sx={{ mr: 2 }} />
            Configure Prediction
          </Box>
        </DialogTitle>
        <DialogContent>
          <Box sx={{ pt: 2 }}>
            <FormControl fullWidth sx={{ mb: 3 }}>
              <InputLabel>Models</InputLabel>
              <Select
                multiple
                value={selectedModels}
                onChange={(e) => setSelectedModels(e.target.value as string[])}
              >
                <MenuItem value="sarima">SARIMA</MenuItem>
                <MenuItem value="prophet">Prophet</MenuItem>
                <MenuItem value="lstm">LSTM</MenuItem>
                <MenuItem value="xgboost">XGBoost</MenuItem>
              </Select>
            </FormControl>

            <TextField
              fullWidth
              label="Prediction Periods"
              type="number"
              value={periods}
              onChange={(e) => setPeriods(parseInt(e.target.value))}
              sx={{ mb: 3 }}
            />

            <FormControl fullWidth sx={{ mb: 3 }}>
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

            <Alert severity="info">
              Based on the analysis, we recommend using{" "}
              {questionData?.prediction_config?.suggested_models?.join(
                " and ",
              ) || "SARIMA and Prophet"}{" "}
              models for this data pattern.
            </Alert>
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setPredictionDialogOpen(false)}>Cancel</Button>
          <Button
            variant="contained"
            startIcon={<PlayArrow />}
            onClick={runPrediction}
            disabled={selectedModels.length === 0}
          >
            Start Prediction
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};

export default QuestionDetail;
