import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Box,
  Paper,
  Typography,
  Button,
  LinearProgress,
  Alert,
  Card,
  CardContent,
  List,
  ListItem,
  ListItemText,
  ListItemIcon,
  Chip,
} from "@mui/material";
import {
  CloudUpload,
  Description,
  InsertDriveFile,
  CheckCircle,
  Error,
} from "@mui/icons-material";
import { useDropzone } from "react-dropzone";
import { uploadFile } from "../services/api";

interface UploadedFile {
  file: File;
  status: "uploading" | "success" | "error";
  sessionId?: string;
  error?: string;
  data?: any;
}

const FileUpload: React.FC = () => {
  const navigate = useNavigate();
  const [uploadedFiles, setUploadedFiles] = useState<UploadedFile[]>([]);
  const [isDragActive, setIsDragActive] = useState(false);

  const handleFileUpload = async (files: File[]) => {
    const newFiles: UploadedFile[] = files.map((file) => ({
      file,
      status: "uploading" as const,
    }));

    setUploadedFiles((prev) => [...prev, ...newFiles]);

    // Upload files one by one
    for (let i = 0; i < files.length; i++) {
      const file = files[i];
      const fileIndex = uploadedFiles.length + i;

      try {
        const response = await uploadFile(file);

        setUploadedFiles((prev) =>
          prev.map((item, index) =>
            index === fileIndex
              ? {
                  ...item,
                  status: "success" as const,
                  sessionId: response.session_id,
                  data: {
                    rows: response.row_count,
                    columns: response.column_count,
                  },
                }
              : item,
          ),
        );
      } catch (error: unknown) {
        const errorMessage = (error as Error)?.message || "Upload failed";
        setUploadedFiles((prev) =>
          prev.map((item, index) =>
            index === fileIndex
              ? {
                  ...item,
                  status: "error" as const,
                  error: errorMessage,
                }
              : item,
          ),
        );
      }
    }
  };

  const {
    getRootProps,
    getInputProps,
    isDragActive: dropzoneActive,
  } = useDropzone({
    accept: {
      "text/csv": [".csv"],
      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [
        ".xlsx",
      ],
      "application/vnd.ms-excel": [".xls"],
    },
    multiple: true,
    onDrop: handleFileUpload,
    onDragEnter: () => setIsDragActive(true),
    onDragLeave: () => setIsDragActive(false),
  });

  const handleAnalyzeFile = (sessionId: string) => {
    navigate(`/data/${sessionId}`);
  };

  const getFileIcon = (filename: string) => {
    const ext = filename.split(".").pop()?.toLowerCase();
    if (ext === "csv") return <Description color="success" />;
    if (ext === "xlsx" || ext === "xls")
      return <InsertDriveFile color="primary" />;
    return <InsertDriveFile />;
  };

  const formatFileSize = (bytes: number) => {
    if (bytes === 0) return "0 Bytes";
    const k = 1024;
    const sizes = ["Bytes", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + " " + sizes[i];
  };

  return (
    <Box sx={{ p: 3 }}>
      <Typography variant="h4" gutterBottom>
        Upload Your Data
      </Typography>
      <Typography variant="subtitle1" color="text.secondary" sx={{ mb: 4 }}>
        Upload CSV or Excel files to start your prediction analysis
      </Typography>

      {/* Dropzone */}
      <Paper
        {...getRootProps()}
        sx={{
          p: 4,
          textAlign: "center",
          border: "2px dashed",
          borderColor:
            isDragActive || dropzoneActive ? "primary.main" : "grey.300",
          bgcolor:
            isDragActive || dropzoneActive ? "primary.50" : "transparent",
          cursor: "pointer",
          transition: "all 0.2s ease-in-out",
          "&:hover": {
            borderColor: "primary.main",
            bgcolor: "primary.50",
          },
          mb: 3,
        }}
      >
        <input {...getInputProps()} />
        <CloudUpload sx={{ fontSize: 48, color: "primary.main", mb: 2 }} />
        <Typography variant="h6" gutterBottom>
          {isDragActive || dropzoneActive
            ? "Drop the files here..."
            : "Drag & drop files here, or click to select files"}
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Supports CSV, XLSX, and XLS files
        </Typography>
        <Button variant="contained" sx={{ mt: 2 }}>
          Browse Files
        </Button>
      </Paper>

      {/* File List */}
      {uploadedFiles.length > 0 && (
        <Card>
          <CardContent>
            <Typography variant="h6" gutterBottom>
              Uploaded Files
            </Typography>
            <List>
              {uploadedFiles.map((uploadedFile, index) => (
                <ListItem key={index} divider>
                  <ListItemIcon>
                    {uploadedFile.status === "uploading" && <LinearProgress />}
                    {uploadedFile.status === "success" && (
                      <CheckCircle color="success" />
                    )}
                    {uploadedFile.status === "error" && <Error color="error" />}
                    {uploadedFile.status !== "uploading" &&
                      getFileIcon(uploadedFile.file.name)}
                  </ListItemIcon>
                  <ListItemText
                    primary={
                      <Box
                        sx={{ display: "flex", alignItems: "center", gap: 1 }}
                      >
                        <Typography variant="subtitle2">
                          {uploadedFile.file.name}
                        </Typography>
                        <Chip
                          size="small"
                          label={formatFileSize(uploadedFile.file.size)}
                          variant="outlined"
                        />
                      </Box>
                    }
                    secondary={
                      <Box sx={{ mt: 1 }}>
                        {uploadedFile.status === "uploading" && (
                          <Typography variant="body2" color="text.secondary">
                            Uploading...
                          </Typography>
                        )}
                        {uploadedFile.status === "success" &&
                          uploadedFile.data && (
                            <Box>
                              <Typography variant="body2" color="success.main">
                                Upload successful! {uploadedFile.data.rows}{" "}
                                rows, {uploadedFile.data.columns} columns
                              </Typography>
                              {uploadedFile.sessionId && (
                                <Button
                                  size="small"
                                  variant="contained"
                                  sx={{ mt: 1 }}
                                  onClick={() =>
                                    handleAnalyzeFile(uploadedFile.sessionId!)
                                  }
                                >
                                  Analyze Data
                                </Button>
                              )}
                            </Box>
                          )}
                        {uploadedFile.status === "error" && (
                          <Alert severity="error" sx={{ mt: 1 }}>
                            {uploadedFile.error}
                          </Alert>
                        )}
                      </Box>
                    }
                  />
                </ListItem>
              ))}
            </List>
          </CardContent>
        </Card>
      )}

      {/* Help Text */}
      <Alert severity="info" sx={{ mt: 3 }}>
        <Typography variant="subtitle2" gutterBottom>
          Tips for best results:
        </Typography>
        <Typography variant="body2" component="ul" sx={{ ml: 2 }}>
          <li>
            Ensure your data has a date column and at least one numeric column
          </li>
          <li>Remove any header rows that don't contain data</li>
          <li>
            Make sure date formats are consistent (e.g., YYYY-MM-DD, MM/DD/YYYY)
          </li>
          <li>Files up to 100MB are supported</li>
        </Typography>
      </Alert>
    </Box>
  );
};

export default FileUpload;
