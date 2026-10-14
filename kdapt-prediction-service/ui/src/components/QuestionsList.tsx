import React, { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import {
  Box,
  Card,
  CardContent,
  CardActions,
  Typography,
  Button,
  Paper,
  Chip,
  LinearProgress,
  Alert,
  TextField,
  InputAdornment,
  IconButton,
  Tooltip,
  CircularProgress,
  Divider,
} from "@mui/material";
import {
  Search,
  Refresh,
  QuestionAnswer,
  TrendingUp,
  Code,
  Visibility,
  Psychology,
  Schedule,
  CheckCircle,
  Warning,
  Delete,
} from "@mui/icons-material";

import {
  getReadyQuestions,
  analyzeQuestions as analyzeQuestionsAPI,
  analyzeSpecificQuestion,
  getOriginalQuestions,
  deleteProcessedQuestion,
  QuestionData,
  OriginalQuestion,
} from "../services/api";

const QuestionsList: React.FC = () => {
  const navigate = useNavigate();
  const [originalQuestions, setOriginalQuestions] = useState<
    OriginalQuestion[]
  >([]);
  const [preprocessedQuestions, setPreprocessedQuestions] = useState<
    QuestionData[]
  >([]);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [analyzingQuestions, setAnalyzingQuestions] = useState<Set<number>>(
    new Set(),
  );
  const [searchTerm, setSearchTerm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  useEffect(() => {
    loadQuestions();
  }, []);

  const loadQuestions = async () => {
    setLoading(true);
    setError(null);
    try {
      const [originalResponse, preprocessedResponse] = await Promise.all([
        getOriginalQuestions(),
        getReadyQuestions(50),
      ]);

      setOriginalQuestions(originalResponse);
      setPreprocessedQuestions(preprocessedResponse);
      setLoading(false);
    } catch (err: any) {
      setError(`Failed to load questions: ${err.message || "Unknown error"}`);
      setLoading(false);
    }
  };

  const analyzeQuestions = async () => {
    setAnalyzing(true);
    setError(null);
    setSuccessMessage(null);
    try {
      await analyzeQuestionsAPI();
      // Reload preprocessed questions after analysis
      const updatedQuestions = await getReadyQuestions(50);
      setPreprocessedQuestions(updatedQuestions);
      setSuccessMessage(
        "Questions analyzed successfully! Check the results below.",
      );
      setAnalyzing(false);

      // Clear success message after 5 seconds
      setTimeout(() => setSuccessMessage(null), 5000);
    } catch (err: any) {
      setError(
        `Failed to analyze questions: ${err.message || "Unknown error"}`,
      );
      setAnalyzing(false);
    }
  };

  const analyzeSpecificQuestionById = async (questionId: number) => {
    setAnalyzingQuestions((prev) => new Set(prev).add(questionId));
    setError(null);
    setSuccessMessage(null);
    try {
      await analyzeSpecificQuestion(questionId);
      // Reload preprocessed questions after analysis
      const updatedQuestions = await getReadyQuestions(50);
      setPreprocessedQuestions(updatedQuestions);
      setSuccessMessage(
        `Question analyzed successfully! The analysis has been updated.`,
      );
      setAnalyzingQuestions((prev) => {
        const newSet = new Set(prev);
        newSet.delete(questionId);
        return newSet;
      });

      // Clear success message after 5 seconds
      setTimeout(() => setSuccessMessage(null), 5000);
    } catch (err: any) {
      setError(`Failed to analyze question: ${err.message || "Unknown error"}`);
      setAnalyzingQuestions((prev) => {
        const newSet = new Set(prev);
        newSet.delete(questionId);
        return newSet;
      });
    }
  };

  const deleteQuestionFromView = async (questionId: number) => {
    setError(null);
    setSuccessMessage(null);
    try {
      const preprocessed = getPreprocessedForQuestion(questionId);
      if (preprocessed) {
        // Delete the processed question from the backend
        await deleteProcessedQuestion(preprocessed.id);
      }

      // Remove from UI state
      setPreprocessedQuestions((prev) =>
        prev.filter((q) => parseInt(q.source_question_id) !== questionId),
      );

      setSuccessMessage("Question removed from prediction view successfully.");
      // Clear success message after 3 seconds
      setTimeout(() => setSuccessMessage(null), 3000);
    } catch (err: any) {
      setError(`Failed to delete question: ${err.message || "Unknown error"}`);
    }
  };

  const getStatusColor = (status: string, score?: number) => {
    if (status === "ready" && score && score >= 0.7) return "success";
    if (status === "ready" || status === "analyzed") return "warning";
    if (status === "pending") return "info";
    return "default";
  };

  const getStatusIcon = (status: string, score?: number) => {
    if (status === "ready" && score && score >= 0.7) return <CheckCircle />;
    if (status === "ready" || status === "analyzed") return <Warning />;
    if (status === "pending") return <Schedule />;
    return <QuestionAnswer />;
  };

  const filteredQuestions = originalQuestions.filter((q) =>
    q.question.toLowerCase().includes(searchTerm.toLowerCase()),
  );

  const getPreprocessedForQuestion = (questionId: number) => {
    return preprocessedQuestions.find(
      (p) => parseInt(p.source_question_id) === questionId,
    );
  };

  // Check if a question exists in original questions (to detect deleted questions)
  const isQuestionStillInSource = (questionId: number) => {
    return originalQuestions.some((q) => q.id === questionId);
  };

  // Get orphaned questions (processed questions whose original is no longer available)
  const getOrphanedQuestions = () => {
    return preprocessedQuestions.filter((p) => {
      const sourceId = parseInt(p.source_question_id);
      return !isQuestionStillInSource(sourceId);
    });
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

  return (
    <Box sx={{ p: 3 }}>
      {/* Header */}
      <Paper
        sx={{
          p: 3,
          mb: 3,
          background: "linear-gradient(135deg, #1976d2 0%, #42a5f5 100%)",
          color: "white",
        }}
      >
        <Typography variant="h4" gutterBottom>
          Question Analysis & Prediction Center
        </Typography>
        <Typography variant="h6" sx={{ opacity: 0.9 }}>
          Transform your Wren-UI analytics questions into intelligent
          predictions
        </Typography>
      </Paper>

      {/* Error Display */}
      {error && (
        <Alert severity="error" sx={{ mb: 3 }} onClose={() => setError(null)}>
          {error}
        </Alert>
      )}

      {/* Success Display */}
      {successMessage && (
        <Alert
          severity="success"
          sx={{ mb: 3 }}
          onClose={() => setSuccessMessage(null)}
        >
          {successMessage}
        </Alert>
      )}

      {/* Controls */}
      <Box
        sx={{
          mb: 3,
          display: "flex",
          gap: 2,
          flexWrap: "wrap",
          alignItems: "center",
        }}
      >
        <TextField
          placeholder="Search questions..."
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          InputProps={{
            startAdornment: (
              <InputAdornment position="start">
                <Search />
              </InputAdornment>
            ),
          }}
          sx={{ minWidth: 300 }}
        />

        <Button
          variant="outlined"
          startIcon={<Refresh />}
          onClick={loadQuestions}
          disabled={loading}
        >
          Refresh
        </Button>

        <Button
          variant="contained"
          startIcon={
            analyzing ? <CircularProgress size={20} /> : <Psychology />
          }
          onClick={analyzeQuestions}
          disabled={analyzing}
        >
          {analyzing ? "Analyzing..." : "Analyze Questions"}
        </Button>
      </Box>

      {/* Error Alert */}
      {error && (
        <Alert severity="error" sx={{ mb: 3 }} onClose={() => setError(null)}>
          {error}
        </Alert>
      )}

      {/* Statistics */}
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: {
            xs: "1fr",
            sm: "1fr 1fr",
            md: "1fr 1fr 1fr 1fr 1fr",
          },
          gap: 2,
          mb: 3,
        }}
      >
        <Box>
          <Card>
            <CardContent sx={{ textAlign: "center" }}>
              <Typography variant="h4" color="primary">
                {originalQuestions.length}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Total Questions
              </Typography>
            </CardContent>
          </Card>
        </Box>
        <Box>
          <Card>
            <CardContent sx={{ textAlign: "center" }}>
              <Typography variant="h4" color="success.main">
                {
                  preprocessedQuestions.filter(
                    (p) => p.status === "ready" && p.confidence_score >= 0.7,
                  ).length
                }
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Ready for Prediction
              </Typography>
            </CardContent>
          </Card>
        </Box>
        <Box>
          <Card>
            <CardContent sx={{ textAlign: "center" }}>
              <Typography variant="h4" color="warning.main">
                {
                  preprocessedQuestions.filter((p) => p.status === "analyzed")
                    .length
                }
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Analyzed
              </Typography>
            </CardContent>
          </Card>
        </Box>
        <Box>
          <Card>
            <CardContent sx={{ textAlign: "center" }}>
              <Typography variant="h4" color="info.main">
                {preprocessedQuestions.reduce(
                  (sum, p) => sum + (p.prediction_count || 0),
                  0,
                )}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Predictions Generated
              </Typography>
            </CardContent>
          </Card>
        </Box>
        <Box>
          <Card>
            <CardContent sx={{ textAlign: "center" }}>
              <Typography variant="h4" color="error.main">
                {getOrphanedQuestions().length}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Orphaned Questions
              </Typography>
            </CardContent>
          </Card>
        </Box>
      </Box>

      {/* Orphaned Questions Alert */}
      {getOrphanedQuestions().length > 0 && (
        <Alert severity="warning" sx={{ mb: 3 }}>
          <Typography variant="subtitle2" gutterBottom>
            {getOrphanedQuestions().length} orphaned question
            {getOrphanedQuestions().length !== 1 ? "s" : ""} found
          </Typography>
          <Typography variant="body2" sx={{ mb: 2 }}>
            These questions have been analyzed but no longer exist in Wren-UI.
            They might have been deleted from the source.
          </Typography>
          <Button
            size="small"
            variant="outlined"
            color="warning"
            startIcon={<Delete />}
            onClick={async () => {
              const orphaned = getOrphanedQuestions();
              try {
                await Promise.all(
                  orphaned.map((q) => deleteProcessedQuestion(q.id)),
                );
                setPreprocessedQuestions((prev) =>
                  prev.filter((p) => !orphaned.some((o) => o.id === p.id)),
                );
                setSuccessMessage(
                  `${orphaned.length} orphaned questions cleaned up successfully.`,
                );
                setTimeout(() => setSuccessMessage(null), 3000);
              } catch (err: any) {
                setError(
                  `Failed to cleanup orphaned questions: ${err.message}`,
                );
              }
            }}
          >
            Clean Up Orphaned Questions
          </Button>
        </Alert>
      )}

      {/* Questions List */}
      <Typography variant="h5" gutterBottom>
        Wren-UI Questions ({filteredQuestions.length})
      </Typography>

      {filteredQuestions.length === 0 ? (
        <Paper sx={{ p: 4, textAlign: "center" }}>
          <QuestionAnswer
            sx={{ fontSize: 60, color: "text.secondary", mb: 2 }}
          />
          <Typography variant="h6" color="text.secondary">
            No questions found
          </Typography>
          <Typography variant="body2" color="text.secondary">
            {searchTerm
              ? "Try adjusting your search terms"
              : "Import some questions from Wren-UI to get started"}
          </Typography>
        </Paper>
      ) : (
        <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
          {filteredQuestions.map((question) => {
            const preprocessed = getPreprocessedForQuestion(question.id);

            return (
              <Box key={question.id}>
                <Card sx={{ "&:hover": { boxShadow: 4 } }}>
                  <CardContent>
                    <Box
                      sx={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "flex-start",
                        mb: 2,
                      }}
                    >
                      <Box sx={{ flex: 1 }}>
                        <Typography variant="h6" gutterBottom>
                          {question.question}
                        </Typography>
                        <Typography
                          variant="body2"
                          color="text.secondary"
                          sx={{ mb: 1 }}
                        >
                          Created:{" "}
                          {question.created_at
                            ? new Date(question.created_at).toLocaleDateString()
                            : "Unknown"}{" "}
                          • Project: {question.project_id} • Status:{" "}
                          {question.status}
                        </Typography>
                      </Box>
                      <Box
                        sx={{ display: "flex", gap: 1, alignItems: "center" }}
                      >
                        {question.response?.rows && (
                          <Chip
                            size="small"
                            label={`${question.response.rows} rows`}
                            color="info"
                          />
                        )}
                        <Chip
                          size="small"
                          label={question.status}
                          color={
                            question.status === "completed"
                              ? "success"
                              : "default"
                          }
                        />
                      </Box>
                    </Box>

                    {/* SQL Preview */}
                    <Box sx={{ mb: 2 }}>
                      <Typography
                        variant="body2"
                        color="text.secondary"
                        gutterBottom
                      >
                        <Code sx={{ mr: 1, fontSize: 16 }} />
                        SQL Query:
                      </Typography>
                      <Paper sx={{ p: 2, bgcolor: "grey.50" }}>
                        <Typography
                          variant="body2"
                          sx={{
                            fontFamily: "monospace",
                            fontSize: "0.85rem",
                            whiteSpace: "pre-wrap",
                            maxHeight: 100,
                            overflow: "auto",
                          }}
                        >
                          {question.sql}
                        </Typography>
                      </Paper>
                    </Box>

                    {/* Preprocessed Information */}
                    {preprocessed ? (
                      <Box>
                        <Divider sx={{ my: 2 }} />
                        <Box
                          sx={{ display: "flex", alignItems: "center", mb: 2 }}
                        >
                          {getStatusIcon(
                            preprocessed.status,
                            preprocessed.confidence_score,
                          )}
                          <Typography
                            variant="subtitle1"
                            sx={{ ml: 1, fontWeight: "bold" }}
                          >
                            Prediction Analysis
                          </Typography>
                          <Chip
                            size="small"
                            label={`${(preprocessed.confidence_score * 100).toFixed(0)}% confidence`}
                            color={getStatusColor(
                              preprocessed.status,
                              preprocessed.confidence_score,
                            )}
                            sx={{ ml: "auto" }}
                          />
                        </Box>

                        <Typography
                          variant="body2"
                          sx={{ mb: 2, fontStyle: "italic" }}
                        >
                          "{preprocessed.suggested_prediction_question}"
                        </Typography>

                        <LinearProgress
                          variant="determinate"
                          value={preprocessed.confidence_score * 100}
                          sx={{ mb: 1 }}
                        />

                        <Typography variant="caption" color="text.secondary">
                          Processed:{" "}
                          {preprocessed.processed_at
                            ? new Date(
                                preprocessed.processed_at,
                              ).toLocaleString()
                            : "Unknown"}
                          {(preprocessed.prediction_count || 0) > 0 && (
                            <>
                              {" "}
                              • {preprocessed.prediction_count} predictions
                              generated
                            </>
                          )}
                        </Typography>
                      </Box>
                    ) : (
                      <Box>
                        <Divider sx={{ my: 2 }} />
                        <Alert severity="info" sx={{ mb: 2 }}>
                          This question hasn't been analyzed for prediction
                          opportunities yet.
                        </Alert>
                      </Box>
                    )}
                  </CardContent>

                  <CardActions sx={{ justifyContent: "space-between" }}>
                    <Box sx={{ display: "flex", gap: 1 }}>
                      <Button
                        size="small"
                        startIcon={<Visibility />}
                        onClick={() => navigate(`/questions/${question.id}`)}
                      >
                        View Details
                      </Button>
                      {preprocessed && (
                        <Tooltip title="Remove from prediction view (does not delete from Wren-UI)">
                          <Button
                            size="small"
                            color="error"
                            startIcon={<Delete />}
                            onClick={() => deleteQuestionFromView(question.id)}
                          >
                            Remove
                          </Button>
                        </Tooltip>
                      )}
                    </Box>

                    {preprocessed && preprocessed.confidence_score >= 0.7 ? (
                      <Button
                        size="small"
                        variant="contained"
                        startIcon={<TrendingUp />}
                        onClick={() =>
                          navigate(`/questions/${question.id}/predict`)
                        }
                      >
                        Generate Prediction
                      </Button>
                    ) : preprocessed ? (
                      <Button
                        size="small"
                        variant="outlined"
                        startIcon={<Psychology />}
                        onClick={() => navigate(`/questions/${question.id}`)}
                      >
                        Review Analysis
                      </Button>
                    ) : (
                      <Button
                        size="small"
                        variant="outlined"
                        startIcon={
                          analyzingQuestions.has(question.id) ? (
                            <CircularProgress size={16} />
                          ) : (
                            <Psychology />
                          )
                        }
                        onClick={() => analyzeSpecificQuestionById(question.id)}
                        disabled={analyzingQuestions.has(question.id)}
                      >
                        {analyzingQuestions.has(question.id)
                          ? "Analyzing..."
                          : "Analyze"}
                      </Button>
                    )}
                  </CardActions>
                </Card>
              </Box>
            );
          })}
        </Box>
      )}
    </Box>
  );
};

export default QuestionsList;
