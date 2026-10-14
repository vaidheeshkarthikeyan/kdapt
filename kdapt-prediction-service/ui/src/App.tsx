import React, { useState } from "react";
import {
  BrowserRouter as Router,
  Routes,
  Route,
  useNavigate,
  useLocation,
} from "react-router-dom";
import { ThemeProvider, createTheme } from "@mui/material/styles";
import CssBaseline from "@mui/material/CssBaseline";
import {
  Box,
  AppBar,
  Toolbar,
  Typography,
  Container,
  Tabs,
  Tab,
} from "@mui/material";

// Components
import Navigation from "./components/Navigation";
import Dashboard from "./components/Dashboard";
import FileUpload from "./components/FileUpload";
import DataPreview from "./components/DataPreview";
import PredictionAnalysis from "./components/PredictionAnalysis";
import QuestionsList from "./components/QuestionsList";
import QuestionDetail from "./components/QuestionDetail";
import QuestionDetailDemo from "./components/QuestionDetailDemo";
import PredictionRunner from "./components/PredictionRunner";
import SessionsList from "./components/SessionsList";

// Create theme
const theme = createTheme({
  palette: {
    mode: "light",
    primary: {
      main: "#1976d2",
    },
    secondary: {
      main: "#dc004e",
    },
    background: {
      default: "#f5f5f5",
    },
  },
  typography: {
    h4: {
      fontWeight: 600,
    },
    h6: {
      fontWeight: 500,
    },
  },
});

function App() {
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Router>
        <Box sx={{ flexGrow: 1 }}>
          <Navigation />

          <Container maxWidth="xl" sx={{ mt: 4, mb: 4 }}>
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route path="/upload" element={<FileUpload />} />
              <Route path="/sessions" element={<SessionsList />} />
              <Route path="/data/:sessionId" element={<DataPreview />} />
              <Route
                path="/analysis/:sessionId"
                element={<PredictionAnalysis />}
              />
              <Route path="/questions" element={<QuestionsList />} />
              <Route
                path="/questions/:questionId"
                element={<QuestionDetailDemo />}
              />
              <Route
                path="/questions/:questionId/predict"
                element={<PredictionRunner />}
              />
            </Routes>
          </Container>
        </Box>
      </Router>
    </ThemeProvider>
  );
}

export default App;
