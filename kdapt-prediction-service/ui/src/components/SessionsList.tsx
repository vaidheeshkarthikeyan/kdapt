import React, { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { getSessions } from "../services/api";
import {
  Box,
  Card,
  CardContent,
  CardActions,
  Typography,
  Button,
  Paper,
  Chip,
  Alert,
  TextField,
  InputAdornment,
  IconButton,
  Tooltip,
  CircularProgress,
  Divider,
  LinearProgress,
} from "@mui/material";
import {
  Search,
  Refresh,
  CloudUpload,
  QuestionAnswer,
  TrendingUp,
  Visibility,
  Psychology,
  Schedule,
  CheckCircle,
  Error,
  PlayArrow,
  DataObject,
} from "@mui/icons-material";

interface PredictionSession {
  session_id: string;
  session_name: string;
  session_type: "file_upload" | "question_derived" | "manual";
  status:
    | "uploading"
    | "processing"
    | "ready"
    | "analyzing"
    | "completed"
    | "error";
  original_filename?: string;
  source_question_id?: string;
  row_count?: number;
  column_count?: number;
  created_at: string;
  updated_at: string;
  prediction_job_count?: number;
  latest_prediction_status?: string;
}

const SessionsList: React.FC = () => {
  const navigate = useNavigate();
  const [sessions, setSessions] = useState<PredictionSession[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState("");

  useEffect(() => {
    loadSessions();
  }, []);

  const loadSessions = async () => {
    setLoading(true);
    setError(null);
    try {
      const sessions = await getSessions();
      setSessions(sessions);
    } catch (err: any) {
      console.error("Error loading sessions:", err);
      setError(err.message || "Failed to load sessions");
    } finally {
      setLoading(false);
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case "ready":
        return <CheckCircle sx={{ color: "success.main" }} />;
      case "completed":
        return <CheckCircle sx={{ color: "success.main" }} />;
      case "processing":
      case "analyzing":
        return <CircularProgress size={20} />;
      case "error":
        return <Error sx={{ color: "error.main" }} />;
      default:
        return <Schedule sx={{ color: "warning.main" }} />;
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case "ready":
        return "success";
      case "completed":
        return "success";
      case "processing":
      case "analyzing":
        return "info";
      case "error":
        return "error";
      default:
        return "warning";
    }
  };

  const getTypeIcon = (type: string) => {
    switch (type) {
      case "file_upload":
        return <CloudUpload sx={{ color: "primary.main" }} />;
      case "question_derived":
        return <QuestionAnswer sx={{ color: "secondary.main" }} />;
      default:
        return <DataObject sx={{ color: "text.secondary" }} />;
    }
  };

  const formatDate = (dateString: string | undefined) => {
    if (!dateString) return "Unknown";
    return (
      new Date(dateString).toLocaleDateString() +
      " " +
      new Date(dateString).toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      })
    );
  };

  const filteredSessions = sessions.filter(
    (session) =>
      session.session_name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (session.original_filename &&
        session.original_filename
          .toLowerCase()
          .includes(searchTerm.toLowerCase())),
  );

  if (loading) {
    return (
      <Box
        display="flex"
        justifyContent="center"
        alignItems="center"
        minHeight="300px"
      >
        <CircularProgress />
        <Typography variant="h6" sx={{ ml: 2 }}>
          Loading sessions...
        </Typography>
      </Box>
    );
  }

  return (
    <Box>
      {/* Header */}
      <Box
        display="flex"
        justifyContent="space-between"
        alignItems="center"
        mb={3}
      >
        <Typography
          variant="h4"
          sx={{ fontWeight: 600, color: "text.primary" }}
        >
          📊 Prediction Sessions
        </Typography>
        <Button
          variant="contained"
          startIcon={<CloudUpload />}
          onClick={() => navigate("/upload")}
          sx={{
            background: "linear-gradient(135deg, #667eea 0%, #764ba2 100%)",
            "&:hover": {
              background: "linear-gradient(135deg, #5a6fd8 0%, #6a4190 100%)",
            },
          }}
        >
          New Upload Session
        </Button>
      </Box>

      {/* Search and Stats */}
      <Paper elevation={1} sx={{ p: 3, mb: 3 }}>
        <Box
          display="flex"
          justifyContent="space-between"
          alignItems="center"
          mb={2}
        >
          <TextField
            placeholder="Search sessions..."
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
          <Tooltip title="Refresh sessions">
            <IconButton onClick={loadSessions}>
              <Refresh />
            </IconButton>
          </Tooltip>
        </Box>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))",
            gap: "16px",
          }}
        >
          <Box textAlign="center">
            <Typography variant="h5" color="primary" fontWeight="600">
              {sessions.length}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Total Sessions
            </Typography>
          </Box>
          <Box textAlign="center">
            <Typography variant="h5" color="success.main" fontWeight="600">
              {
                sessions.filter(
                  (s) => s.status === "ready" || s.status === "completed",
                ).length
              }
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Ready for Analysis
            </Typography>
          </Box>
          <Box textAlign="center">
            <Typography variant="h5" color="info.main" fontWeight="600">
              {
                sessions.filter((s) => s.session_type === "question_derived")
                  .length
              }
            </Typography>
            <Typography variant="body2" color="text.secondary">
              From Questions
            </Typography>
          </Box>
          <Box textAlign="center">
            <Typography variant="h5" color="secondary.main" fontWeight="600">
              {sessions.filter((s) => s.session_type === "file_upload").length}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              File Uploads
            </Typography>
          </Box>
        </div>
      </Paper>

      {/* Error Alert */}
      {error && (
        <Alert severity="error" sx={{ mb: 3 }}>
          {error}
        </Alert>
      )}

      {/* Sessions Grid */}
      {filteredSessions.length === 0 ? (
        <Paper elevation={1} sx={{ p: 6, textAlign: "center" }}>
          <DataObject sx={{ fontSize: 60, color: "text.disabled", mb: 2 }} />
          <Typography variant="h6" color="text.secondary" gutterBottom>
            No prediction sessions found
          </Typography>
          <Typography variant="body2" color="text.secondary" mb={3}>
            Create your first prediction session by uploading data or analyzing
            WrenAI questions.
          </Typography>
          <Button
            variant="contained"
            startIcon={<CloudUpload />}
            onClick={() => navigate("/upload")}
            sx={{ mr: 2 }}
          >
            Upload Data
          </Button>
          <Button
            variant="outlined"
            startIcon={<QuestionAnswer />}
            onClick={() => navigate("/questions")}
          >
            View Questions
          </Button>
        </Paper>
      ) : (
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fill, minmax(350px, 1fr))",
            gap: "24px",
          }}
        >
          {filteredSessions.map((session) => (
            <div key={session.session_id}>
              <Card
                elevation={2}
                sx={{
                  height: "100%",
                  display: "flex",
                  flexDirection: "column",
                  transition: "all 0.3s ease",
                  "&:hover": {
                    transform: "translateY(-4px)",
                    boxShadow: "0 8px 25px rgba(0,0,0,0.12)",
                  },
                }}
              >
                <CardContent sx={{ flexGrow: 1, pb: 1 }}>
                  {/* Session Header */}
                  <Box
                    display="flex"
                    alignItems="flex-start"
                    justifyContent="space-between"
                    mb={2}
                  >
                    <Box display="flex" alignItems="center" gap={1}>
                      {getTypeIcon(session.session_type)}
                      <Typography
                        variant="h6"
                        sx={{ fontWeight: 600, lineHeight: 1.2 }}
                      >
                        {session.session_name}
                      </Typography>
                    </Box>
                    {getStatusIcon(session.status)}
                  </Box>

                  {/* Session Status */}
                  <Box display="flex" gap={1} mb={2} flexWrap="wrap">
                    <Chip
                      label={session.status}
                      color={getStatusColor(session.status) as any}
                      size="small"
                      variant="outlined"
                    />
                    <Chip
                      label={session.session_type.replace("_", " ")}
                      size="small"
                      sx={{ textTransform: "capitalize" }}
                    />
                  </Box>

                  {/* Session Details */}
                  <Box sx={{ mb: 2 }}>
                    {session.row_count && (
                      <Typography
                        variant="body2"
                        color="text.secondary"
                        gutterBottom
                      >
                        📊 {session.row_count.toLocaleString()} rows ×{" "}
                        {session.column_count} columns
                      </Typography>
                    )}

                    {session.original_filename && (
                      <Typography
                        variant="body2"
                        color="text.secondary"
                        gutterBottom
                      >
                        📁 {session.original_filename}
                      </Typography>
                    )}

                    {session.prediction_job_count !== undefined &&
                      session.prediction_job_count > 0 && (
                        <Typography
                          variant="body2"
                          color="text.secondary"
                          gutterBottom
                        >
                          🤖 {session.prediction_job_count} prediction job(s)
                        </Typography>
                      )}

                    <Typography variant="caption" color="text.disabled">
                      Created: {formatDate(session.created_at)}
                    </Typography>
                  </Box>

                  {/* Progress for processing sessions */}
                  {(session.status === "processing" ||
                    session.status === "analyzing") && (
                    <LinearProgress sx={{ mt: 1, borderRadius: 1 }} />
                  )}
                </CardContent>

                <Divider />

                <CardActions sx={{ p: 2, pt: 1.5 }}>
                  <Button
                    size="small"
                    startIcon={<Visibility />}
                    onClick={() => navigate(`/data/${session.session_id}`)}
                  >
                    View Data
                  </Button>

                  {(session.status === "ready" ||
                    session.status === "completed") && (
                    <Button
                      size="small"
                      startIcon={<TrendingUp />}
                      onClick={() =>
                        navigate(`/analysis/${session.session_id}`)
                      }
                      color="primary"
                    >
                      Analyze
                    </Button>
                  )}

                  {session.status === "ready" && (
                    <Button
                      size="small"
                      startIcon={<PlayArrow />}
                      onClick={() =>
                        navigate(`/analysis/${session.session_id}`)
                      }
                      variant="contained"
                      sx={{ ml: "auto" }}
                    >
                      Start Prediction
                    </Button>
                  )}
                </CardActions>
              </Card>
            </div>
          ))}
        </div>
      )}
    </Box>
  );
};

export default SessionsList;
