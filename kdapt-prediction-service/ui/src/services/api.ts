import axios from "axios";

// Create axios instance with base configuration
const api = axios.create({
  baseURL: "http://localhost:8001/api",
  timeout: 300000, // 5 minutes for large file uploads and predictions
});

// Types
export interface UploadResponse {
  success: boolean;
  session_id: string;
  original_filename: string;
  file_size: number;
  row_count: number;
  column_count: number;
  status: string;
  message: string;
}

export interface DatasetInfo {
  session_id: string;
  filename: string;
  rows: number;
  columns: number;
  column_names: string[];
  column_types: Record<string, string>;
  missing_values: Record<string, number>;
  sample_data: any[];
  date_columns: string[];
  numeric_columns: string[];
}

export interface DataPreview {
  rows: any[];
  total_rows: number;
  page: number;
  page_size: number;
  has_more: boolean;
}

export interface DataInsights {
  data_quality: {
    total_rows: number;
    total_columns: number;
    missing_percentage: number;
    duplicate_rows: number;
    memory_usage: number;
  };
  column_analysis: Record<string, any>;
  trends: {
    has_time_series?: boolean;
    date_columns?: string[];
    target_candidates?: string[];
  };
  model_recommendations: Array<{
    model: string;
    reason: string;
    confidence: number;
  }>;
  suggested_questions: Array<{
    question: string;
    config: {
      date_column: string;
      target_column: string;
      periods: number;
      frequency: string;
    };
  }>;
}

export interface PredictionResult {
  request_id: string;
  predictions: Array<{
    model_name: string;
    values: number[];
    dates: string[];
    metrics: Record<string, number>;
    confidence_score: number;
  }>;
  ensemble?: {
    model_name: string;
    values: number[];
    dates: string[];
    metrics: Record<string, number>;
    confidence_score: number;
  };
  status: string;
  error_message: string;
  timestamp: number;
}

// API Functions
export const uploadFile = async (file: File): Promise<UploadResponse> => {
  const formData = new FormData();
  formData.append("file", file);

  const response = await api.post<UploadResponse>("/upload", formData, {
    headers: {
      "Content-Type": "multipart/form-data",
    },
  });

  return response.data;
};

export const getDatasetInfo = async (
  sessionId: string,
): Promise<DatasetInfo> => {
  // Get session metadata
  const sessionResponse = await api.get<{ success: boolean; data: any }>(
    `/sessions/${sessionId}`,
  );
  const sessionData = sessionResponse.data.data;

  // Get column analysis from new endpoint
  const columnsResponse = await api.get<{
    success: boolean;
    columns: string[];
    column_types: Record<string, string>;
    numeric_columns: string[];
    date_columns: string[];
  }>(`/sessions/${sessionId}/columns`);
  const columnsData = columnsResponse.data;

  // Get sample data
  const dataResponse = await api.get<{ success: boolean; data: any[] }>(
    `/sessions/${sessionId}/data?limit=5`,
  );
  const sampleData = dataResponse.data.data || [];

  // Extract column information from response
  const columnNames = columnsData.columns || [];
  const dateColumns = columnsData.date_columns || [];
  const numericColumns = columnsData.numeric_columns || [];
  const columnTypes = columnsData.column_types || {};

  // Build missing values (not provided by API yet, so use empty)
  const missingValues: Record<string, number> = {};
  columnNames.forEach((col) => {
    missingValues[col] = 0; // Default to 0 missing values
  });

  return {
    session_id: sessionData.session_id,
    filename: sessionData.original_filename || "Unknown",
    rows: sessionData.row_count || sampleData.length,
    columns: columnNames.length,
    column_names: columnNames,
    column_types: columnTypes,
    missing_values: missingValues,
    sample_data: sampleData,
    date_columns: dateColumns,
    numeric_columns: numericColumns,
  };
};

export const getDataPreview = async (
  sessionId: string,
  page: number = 0,
  pageSize: number = 50,
): Promise<DataPreview> => {
  const response = await api.get<{ success: boolean; data: DataPreview }>(
    `/data/${sessionId}?page=${page}&page_size=${pageSize}`,
  );
  return response.data.data;
};

export const analyzeDataset = async (
  sessionId: string,
): Promise<DataInsights> => {
  const response = await api.post<{ success: boolean; data: DataInsights }>(
    `/analysis/${sessionId}`,
  );
  return response.data.data;
};

export const generatePrediction = async (
  sessionId: string,
  config: {
    target_column: string;
    periods: number;
    frequency: string;
    models: string[];
  },
): Promise<PredictionResult> => {
  // Step 1: Create prediction job
  const createResponse = await api.post<{
    success: boolean;
    prediction_id: string;
    session_id: string;
    status: string;
  }>("/predictions", {
    session_id: sessionId,
    date_column: "date", // Default assumption - should be configurable
    ...config,
  });

  if (!createResponse.data.success) {
    throw new Error("Failed to create prediction job");
  }

  const predictionId = createResponse.data.prediction_id;

  // Step 2: Execute prediction using prediction_id and correct endpoint
  const executeResponse = await api.post<{
    success: boolean;
    status: string;
  }>(`/predictions/${predictionId}/run`);

  if (!executeResponse.data.success) {
    throw new Error("Failed to execute prediction job");
  }

  // Return prediction info with the prediction_id for tracking
  return {
    request_id: predictionId,
    predictions: [],
    status: "running",
    error_message: "",
    timestamp: Date.now(),
  };
};

// Session Management API Functions
export const getSessions = async (): Promise<any[]> => {
  const response = await api.get<{ success: boolean; data: any[] }>(
    "/sessions",
  );
  return response.data.data;
};

// Question Analysis API Functions
export interface WrenAIData {
  success: boolean;
  rows: any[];
  columns: string[];
  row_count: number;
  sql: string;
  retrieval_timestamp: string;
  source: string;
}

export interface PredictionHistoryItem {
  prediction_id: string;
  session_id: string;
  status: string;
  created_at: string;
  started_at?: string;
  progress_percentage?: number;
  models: string[];
  target_column: string;
  date_column: string;
  periods: number;
  frequency: string;
  error?: string;
  database_error?: string;
  memory_only?: boolean;
}

export interface QuestionData {
  id: number;
  source_question_id: string;
  original_question: string;
  suggested_prediction_question: string;
  confidence_score: number;
  status: string;
  source_type: string;
  project_id?: number;
  original_sql?: string;
  prediction_config: any;
  data_analysis: any;
  created_at: string;
  updated_at?: string;
  processed_at?: string;
  prediction_count?: number;
  response?: {
    success: boolean;
    rows: number;
    data?: any[];
    summary?: string;
    query_id?: string;
    status?: string;
    data_available?: boolean;
    sql_query?: string;
  };
  // Enhanced fields from WrenAI integration
  wrenai_data?: WrenAIData | null;
  wrenai_error?: string | null;
  prediction_history?: PredictionHistoryItem[];
  prediction_available?: boolean;
  can_run_prediction?: boolean;
  enhanced_timestamp?: string;
}

export interface OriginalQuestion {
  id: number;
  project_id: number;
  question: string;
  sql: string;
  status: string;
  created_at: string;
  response?: {
    success: boolean;
    rows: number;
    data?: any[];
    summary?: string;
    query_id?: string;
    status?: string;
    data_available?: boolean;
    sql_query?: string;
  };
}

export const analyzeQuestions = async (
  projectId?: number,
): Promise<{ questions: QuestionData[] }> => {
  const response = await api.post<{
    success: boolean;
    data: { questions: QuestionData[] };
  }>("/questions/analyze", projectId ? { project_id: projectId } : {});
  return response.data.data;
};

export const analyzeSpecificQuestion = async (
  questionId: number,
): Promise<{ question: QuestionData }> => {
  const response = await api.post<{
    success: boolean;
    data: { question: QuestionData };
  }>("/questions/analyze", { question_ids: [questionId] });
  return response.data.data;
};

export const getReadyQuestions = async (
  limit: number = 50,
): Promise<QuestionData[]> => {
  const response = await api.get<{ success: boolean; data: QuestionData[] }>(
    `/questions/ready?limit=${limit}`,
  );
  return response.data.data;
};

export const getQuestionById = async (
  questionId: number,
): Promise<QuestionData> => {
  const response = await api.get<{ success: boolean; data: QuestionData }>(
    `/questions/${questionId}`,
  );
  return response.data.data;
};

export const getOriginalQuestions = async (): Promise<OriginalQuestion[]> => {
  const response = await api.get<{
    success: boolean;
    data: OriginalQuestion[];
  }>("/questions/original");
  return response.data.data;
};

export const getOriginalQuestionById = async (
  questionId: number,
): Promise<OriginalQuestion | null> => {
  try {
    const allQuestions = await getOriginalQuestions();
    return allQuestions.find((q) => q.id === questionId) || null;
  } catch (error) {
    console.error("Error getting original question by ID:", error);
    return null;
  }
};

export const getQuestionData = async (
  questionId: number,
): Promise<{
  success: boolean;
  data: any[];
  rows: number;
  columns: string[];
  question: { id: number; question: string; sql: string };
}> => {
  const response = await api.get<{
    success: boolean;
    data: any[];
    rows: number;
    columns: string[];
    question: { id: number; question: string; sql: string };
  }>(`/questions/${questionId}/data`);
  return response.data;
};

export const deleteProcessedQuestion = async (
  questionId: number,
): Promise<void> => {
  const response = await api.delete<{ success: boolean; message: string }>(
    `/questions/${questionId}`,
  );
  if (!response.data.success) {
    throw new Error(response.data.message || "Failed to delete question");
  }
};

export const createPredictionFromQuestion = async (
  questionId: number,
  config: {
    models: string[];
    periods: number;
    frequency: string;
  },
): Promise<{ session_id: string; status: string }> => {
  const response = await api.post<{
    success: boolean;
    data: { session_id: string; status: string };
  }>(`/questions/${questionId}/predict`, config);
  return response.data.data;
};

export const createPredictionSessionFromQuestion = async (
  questionId: number,
): Promise<{
  success: boolean;
  session_id: string;
  session_name: string;
  data_info: {
    rows: number;
    columns: number;
    source: string;
  };
  message: string;
  redirect_url: string;
}> => {
  const response = await api.post<{
    success: boolean;
    session_id: string;
    session_name: string;
    data_info: {
      rows: number;
      columns: number;
      source: string;
    };
    message: string;
    redirect_url: string;
  }>(`/questions/${questionId}/prediction/create`);
  return response.data;
};

export const getPredictionStatus = async (
  sessionId: string,
): Promise<{
  session_id: string;
  status: string;
  progress_percentage?: number;
  prediction_results?: PredictionResult;
  error_message?: string;
}> => {
  const response = await api.get<{
    success: boolean;
    session_id: string;
    status: string;
    progress_percentage?: number;
    prediction_results?: PredictionResult;
    error_message?: string;
  }>(`/predictions/${sessionId}`);
  return {
    session_id: response.data.session_id,
    status: response.data.status,
    progress_percentage: response.data.progress_percentage,
    prediction_results: response.data.prediction_results,
    error_message: response.data.error_message,
  };
};

export const getPredictionStatusByPredictionId = async (
  predictionId: string,
): Promise<{
  prediction_id: string;
  session_id: string;
  status: string;
  progress_percentage?: number;
  error_message?: string;
}> => {
  // Get all predictions and find the one with matching prediction_id
  const response = await api.get<{
    success: boolean;
    data: Array<{
      prediction_id: string;
      session_id: string;
      status: string;
      progress_percentage?: number;
      error?: string;
      error_message?: string;
    }>;
  }>("/predictions");

  const prediction = response.data.data.find(
    (p) => p.prediction_id === predictionId,
  );
  if (!prediction) {
    throw new Error(`Prediction ${predictionId} not found`);
  }

  return {
    prediction_id: prediction.prediction_id,
    session_id: prediction.session_id,
    status: prediction.status,
    progress_percentage: prediction.progress_percentage || 0,
    error_message: prediction.error || prediction.error_message,
  };
};

// Get WrenAI data for a specific question
export const getQuestionWrenaiData = async (
  questionId: number,
): Promise<WrenAIData> => {
  const response = await api.get<{
    success: boolean;
    question_id: number;
    wrenai_data?: WrenAIData;
    error?: string;
  }>(`/questions/${questionId}/wrenai-data`);

  if (!response.data.success || !response.data.wrenai_data) {
    throw new Error(response.data.error || "Failed to fetch WrenAI data");
  }

  return response.data.wrenai_data;
};

// Get prediction jobs for a specific session
export const getSessionPredictions = async (
  sessionId: string,
): Promise<PredictionHistoryItem[]> => {
  const response = await api.get<{
    success: boolean;
    data: PredictionHistoryItem[];
    count: number;
  }>(`/predictions?session_id=${sessionId}`);
  return response.data.data;
};

// Helper function to check if backend is available
export const checkBackendHealth = async (): Promise<boolean> => {
  try {
    await axios.get("/health");
    return true;
  } catch {
    return false;
  }
};

export default api;
