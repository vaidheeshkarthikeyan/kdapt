import React, { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  Box,
  Typography,
  Card,
  CardContent,
  Grid,
  Chip,
  Alert,
  Button,
  CircularProgress,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
  TablePagination,
} from "@mui/material";
import {
  Assessment,
  TrendingUp,
  Error as ErrorIcon,
  CheckCircle,
  Warning,
} from "@mui/icons-material";
import {
  getDatasetInfo,
  getDataPreview,
  analyzeDataset,
} from "../services/api";
import type {
  DatasetInfo,
  DataPreview as DataPreviewType,
  DataInsights,
} from "../services/api";

const DataPreview: React.FC = () => {
  const { sessionId } = useParams<{ sessionId: string }>();
  const navigate = useNavigate();

  const [datasetInfo, setDatasetInfo] = useState<DatasetInfo | null>(null);
  const [previewData, setPreviewData] = useState<DataPreviewType | null>(null);
  const [insights, setInsights] = useState<DataInsights | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(0);
  const [rowsPerPage, setRowsPerPage] = useState(25);

  useEffect(() => {
    if (!sessionId) return;

    const loadData = async () => {
      try {
        setLoading(true);

        // Load dataset info and preview data in parallel
        const [infoResponse, previewResponse] = await Promise.all([
          getDatasetInfo(sessionId),
          getDataPreview(sessionId, page, rowsPerPage),
        ]);

        setDatasetInfo(infoResponse);
        setPreviewData(previewResponse);

        // Load insights
        const insightsResponse = await analyzeDataset(sessionId);
        setInsights(insightsResponse);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load data");
      } finally {
        setLoading(false);
      }
    };

    loadData();
  }, [sessionId, page, rowsPerPage]);

  const handleChangePage = async (event: unknown, newPage: number) => {
    setPage(newPage);
    if (sessionId) {
      try {
        const newPreviewData = await getDataPreview(
          sessionId,
          newPage,
          rowsPerPage,
        );
        setPreviewData(newPreviewData);
      } catch (err) {
        setError("Failed to load page data");
      }
    }
  };

  const handleChangeRowsPerPage = async (
    event: React.ChangeEvent<HTMLInputElement>,
  ) => {
    const newRowsPerPage = parseInt(event.target.value, 10);
    setRowsPerPage(newRowsPerPage);
    setPage(0);

    if (sessionId) {
      try {
        const newPreviewData = await getDataPreview(
          sessionId,
          0,
          newRowsPerPage,
        );
        setPreviewData(newPreviewData);
      } catch (err) {
        setError("Failed to load page data");
      }
    }
  };

  const handleStartPrediction = () => {
    navigate(`/analysis/${sessionId}`);
  };

  if (loading) {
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

  if (error) {
    return (
      <Alert severity="error" sx={{ m: 3 }}>
        {error}
      </Alert>
    );
  }

  if (!datasetInfo || !previewData) {
    return (
      <Alert severity="warning" sx={{ m: 3 }}>
        Dataset not found
      </Alert>
    );
  }

  const getDataQualityColor = (percentage: number) => {
    if (percentage <= 5) return "success";
    if (percentage <= 15) return "warning";
    return "error";
  };

  const getDataQualityIcon = (percentage: number) => {
    if (percentage <= 5) return <CheckCircle />;
    if (percentage <= 15) return <Warning />;
    return <ErrorIcon />;
  };

  return (
    <Box sx={{ p: 3 }}>
      {/* Header */}
      <Box sx={{ mb: 3 }}>
        <Typography variant="h4" gutterBottom>
          Data Analysis: {datasetInfo.filename}
        </Typography>
        <Typography variant="subtitle1" color="text.secondary">
          Review your data and insights before generating predictions
        </Typography>
      </Box>

      {/* Data Overview */}
      <Grid container spacing={3} sx={{ mb: 3 }}>
        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
          <Card>
            <CardContent sx={{ textAlign: "center" }}>
              <Typography variant="h4" color="primary.main">
                {datasetInfo.rows.toLocaleString()}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Total Rows
              </Typography>
            </CardContent>
          </Card>
        </Grid>
        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
          <Card>
            <CardContent sx={{ textAlign: "center" }}>
              <Typography variant="h4" color="secondary.main">
                {datasetInfo.columns}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Columns
              </Typography>
            </CardContent>
          </Card>
        </Grid>
        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
          <Card>
            <CardContent sx={{ textAlign: "center" }}>
              <Typography variant="h4" color="success.main">
                {datasetInfo.date_columns.length}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Date Columns
              </Typography>
            </CardContent>
          </Card>
        </Grid>
        <Grid size={{ xs: 12, sm: 6, md: 3 }}>
          <Card>
            <CardContent sx={{ textAlign: "center" }}>
              <Typography variant="h4" color="warning.main">
                {datasetInfo.numeric_columns.length}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Numeric Columns
              </Typography>
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      {/* Insights */}
      {insights && (
        <Grid container spacing={3} sx={{ mb: 3 }}>
          <Grid size={{ xs: 12, md: 6 }}>
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>
                  Data Quality
                </Typography>
                <Box sx={{ display: "flex", alignItems: "center", mb: 2 }}>
                  {getDataQualityIcon(insights.data_quality.missing_percentage)}
                  <Typography variant="body1" sx={{ ml: 1 }}>
                    {insights.data_quality.missing_percentage.toFixed(1)}%
                    missing values
                  </Typography>
                </Box>
                <Typography variant="body2" color="text.secondary">
                  {insights.data_quality.duplicate_rows} duplicate rows found
                </Typography>
              </CardContent>
            </Card>
          </Grid>
          <Grid size={{ xs: 12, md: 6 }}>
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>
                  Column Types
                </Typography>
                <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1 }}>
                  {datasetInfo.date_columns.map((col) => (
                    <Chip
                      key={col}
                      label={col}
                      size="small"
                      color="primary"
                      variant="outlined"
                    />
                  ))}
                  {datasetInfo.numeric_columns.map((col) => (
                    <Chip
                      key={col}
                      label={col}
                      size="small"
                      color="success"
                      variant="outlined"
                    />
                  ))}
                </Box>
              </CardContent>
            </Card>
          </Grid>
        </Grid>
      )}

      {/* Model Recommendations */}
      {insights?.model_recommendations &&
        insights.model_recommendations.length > 0 && (
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Recommended Models
              </Typography>
              <Grid container spacing={2}>
                {insights.model_recommendations.map((rec, index) => (
                  <Grid size={{ xs: 12, sm: 6, md: 4 }} key={index}>
                    <Card variant="outlined">
                      <CardContent>
                        <Typography variant="subtitle1" gutterBottom>
                          {rec.model}
                        </Typography>
                        <Typography
                          variant="body2"
                          color="text.secondary"
                          sx={{ mb: 1 }}
                        >
                          {rec.reason}
                        </Typography>
                        <Box sx={{ display: "flex", alignItems: "center" }}>
                          <Typography variant="body2" sx={{ mr: 1 }}>
                            Confidence:
                          </Typography>
                          <Chip
                            label={`${(rec.confidence * 100).toFixed(0)}%`}
                            size="small"
                            color={rec.confidence > 0.7 ? "success" : "warning"}
                          />
                        </Box>
                      </CardContent>
                    </Card>
                  </Grid>
                ))}
              </Grid>
            </CardContent>
          </Card>
        )}

      {/* Suggested Questions */}
      {insights?.suggested_questions &&
        insights.suggested_questions.length > 0 && (
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Suggested Analysis Questions
              </Typography>
              {insights.suggested_questions
                .slice(0, 3)
                .map((question, index) => (
                  <Alert key={index} severity="info" sx={{ mb: 1 }}>
                    {question.question}
                  </Alert>
                ))}
            </CardContent>
          </Card>
        )}

      {/* Data Preview Table */}
      <Card>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            Data Preview
          </Typography>
          <TableContainer component={Paper} variant="outlined">
            <Table size="small">
              <TableHead>
                <TableRow>
                  {datasetInfo.column_names.map((column) => (
                    <TableCell key={column} sx={{ fontWeight: "bold" }}>
                      {column}
                    </TableCell>
                  ))}
                </TableRow>
              </TableHead>
              <TableBody>
                {previewData.rows.map((row, index) => (
                  <TableRow key={index}>
                    {datasetInfo.column_names.map((column) => (
                      <TableCell key={column}>
                        {row[column]?.toString() || "-"}
                      </TableCell>
                    ))}
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
          <TablePagination
            component="div"
            count={previewData.total_rows}
            page={page}
            onPageChange={handleChangePage}
            rowsPerPage={rowsPerPage}
            onRowsPerPageChange={handleChangeRowsPerPage}
            rowsPerPageOptions={[10, 25, 50, 100]}
          />
        </CardContent>
      </Card>

      {/* Actions */}
      <Box sx={{ mt: 3, display: "flex", justifyContent: "center" }}>
        <Button
          variant="contained"
          size="large"
          startIcon={<TrendingUp />}
          onClick={handleStartPrediction}
          disabled={
            datasetInfo.date_columns.length === 0 ||
            datasetInfo.numeric_columns.length === 0
          }
        >
          Start Prediction Analysis
        </Button>
      </Box>

      {(datasetInfo.date_columns.length === 0 ||
        datasetInfo.numeric_columns.length === 0) && (
        <Alert severity="warning" sx={{ mt: 2 }}>
          To generate predictions, your dataset needs at least one date column
          and one numeric column.
        </Alert>
      )}
    </Box>
  );
};

export default DataPreview;
