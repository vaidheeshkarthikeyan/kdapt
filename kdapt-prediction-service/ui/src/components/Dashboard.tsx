import React from "react";
import { useNavigate } from "react-router-dom";
import {
  Box,
  Card,
  CardContent,
  CardActions,
  Typography,
  Button,
  Paper,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
} from "@mui/material";
import {
  CloudUpload,
  Analytics,
  TrendingUp,
  Assessment,
  DataObject,
  Timeline,
  QuestionAnswer,
  Psychology,
} from "@mui/icons-material";

const Dashboard: React.FC = () => {
  const navigate = useNavigate();

  const features = [
    {
      title: "Question Analysis",
      description:
        "Analyze existing Wren-UI questions and generate prediction opportunities",
      icon: <QuestionAnswer sx={{ fontSize: 40 }} />,
      action: () => navigate("/questions"),
      buttonText: "View Questions",
      color: "primary.main",
    },
    {
      title: "Upload Data",
      description:
        "Upload CSV or Excel files to get started with your prediction analysis",
      icon: <CloudUpload sx={{ fontSize: 40 }} />,
      action: () => navigate("/upload"),
      buttonText: "Upload Files",
      color: "secondary.main",
    },
    {
      title: "AI Predictions",
      description:
        "Generate predictions using SARIMA, Prophet, and advanced ML models",
      icon: <Psychology sx={{ fontSize: 40 }} />,
      action: () => navigate("/questions"),
      buttonText: "Start Predicting",
      color: "success.main",
    },
    {
      title: "Interactive Dashboard",
      description:
        "Visualize predictions with interactive charts and comprehensive reports",
      icon: <Assessment sx={{ fontSize: 40 }} />,
      action: () => {},
      buttonText: "See Examples",
      color: "warning.main",
    },
  ];

  const capabilities = [
    "Automatic Wren-UI question analysis",
    "Temporal pattern recognition",
    "Intelligent prediction opportunities",
    "Multi-model ML predictions (SARIMA, Prophet)",
    "Interactive visualization dashboard",
    "Session-based prediction workflows",
    "Privacy-first data processing",
    "Comprehensive statistical analysis",
  ];

  return (
    <Box sx={{ p: 3 }}>
      {/* Hero Section */}
      <Paper
        sx={{
          p: 4,
          mb: 4,
          background: "linear-gradient(135deg, #1976d2 0%, #42a5f5 100%)",
          color: "white",
          textAlign: "center",
        }}
      >
        <Typography variant="h3" component="h1" gutterBottom>
          KDAPT Question-Driven Predictions
        </Typography>
        <Typography variant="h6" sx={{ mb: 3, opacity: 0.9 }}>
          Transform your Wren-UI analytics questions into powerful ML
          predictions
        </Typography>
        <Box
          sx={{
            display: "flex",
            gap: 2,
            justifyContent: "center",
            flexWrap: "wrap",
          }}
        >
          <Button
            variant="contained"
            size="large"
            sx={{
              bgcolor: "white",
              color: "primary.main",
              "&:hover": { bgcolor: "grey.100" },
            }}
            startIcon={<QuestionAnswer />}
            onClick={() => navigate("/questions")}
          >
            Analyze Questions
          </Button>
          <Button
            variant="outlined"
            size="large"
            sx={{
              color: "white",
              borderColor: "white",
              "&:hover": {
                borderColor: "grey.300",
                bgcolor: "rgba(255,255,255,0.1)",
              },
            }}
            startIcon={<CloudUpload />}
            onClick={() => navigate("/upload")}
          >
            Upload Data
          </Button>
        </Box>
      </Paper>

      {/* Features Grid */}
      <Typography variant="h4" gutterBottom sx={{ mb: 3 }}>
        Features
      </Typography>
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: {
            xs: "1fr",
            sm: "1fr 1fr",
            md: "1fr 1fr 1fr 1fr",
          },
          gap: 3,
          mb: 4,
        }}
      >
        {features.map((feature, index) => (
          <Box key={index}>
            <Card
              sx={{
                height: "100%",
                display: "flex",
                flexDirection: "column",
                transition: "transform 0.2s ease-in-out",
                "&:hover": {
                  transform: "translateY(-4px)",
                  boxShadow: 4,
                },
              }}
            >
              <CardContent sx={{ flexGrow: 1, textAlign: "center" }}>
                <Box sx={{ color: feature.color, mb: 2 }}>{feature.icon}</Box>
                <Typography variant="h6" component="h2" gutterBottom>
                  {feature.title}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  {feature.description}
                </Typography>
              </CardContent>
              <CardActions sx={{ justifyContent: "center", pb: 2 }}>
                <Button
                  size="small"
                  variant="outlined"
                  onClick={feature.action}
                >
                  {feature.buttonText}
                </Button>
              </CardActions>
            </Card>
          </Box>
        ))}
      </Box>

      {/* Capabilities Section */}
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" },
          gap: 3,
        }}
      >
        <Box>
          <Card>
            <CardContent>
              <Typography variant="h5" gutterBottom>
                Platform Capabilities
              </Typography>
              <List>
                {capabilities.map((capability, index) => (
                  <ListItem key={index} sx={{ pl: 0 }}>
                    <ListItemIcon>
                      <TrendingUp color="success" />
                    </ListItemIcon>
                    <ListItemText primary={capability} />
                  </ListItem>
                ))}
              </List>
            </CardContent>
          </Card>
        </Box>

        <Box>
          <Card>
            <CardContent>
              <Typography variant="h5" gutterBottom>
                How It Works
              </Typography>
              <List>
                <ListItem>
                  <ListItemIcon>
                    <Box
                      sx={{
                        bgcolor: "primary.main",
                        color: "white",
                        borderRadius: "50%",
                        width: 24,
                        height: 24,
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        fontSize: 14,
                        fontWeight: "bold",
                      }}
                    >
                      1
                    </Box>
                  </ListItemIcon>
                  <ListItemText
                    primary="Analyze Wren-UI Questions"
                    secondary="Import and analyze existing analytics questions from Wren-UI"
                  />
                </ListItem>
                <ListItem>
                  <ListItemIcon>
                    <Box
                      sx={{
                        bgcolor: "secondary.main",
                        color: "white",
                        borderRadius: "50%",
                        width: 24,
                        height: 24,
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        fontSize: 14,
                        fontWeight: "bold",
                      }}
                    >
                      2
                    </Box>
                  </ListItemIcon>
                  <ListItemText
                    primary="Temporal Pattern Recognition"
                    secondary="AI identifies temporal patterns and generates prediction opportunities"
                  />
                </ListItem>
                <ListItem>
                  <ListItemIcon>
                    <Box
                      sx={{
                        bgcolor: "success.main",
                        color: "white",
                        borderRadius: "50%",
                        width: 24,
                        height: 24,
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        fontSize: 14,
                        fontWeight: "bold",
                      }}
                    >
                      3
                    </Box>
                  </ListItemIcon>
                  <ListItemText
                    primary="Generate Predictions"
                    secondary="Choose models and parameters to generate accurate forecasts"
                  />
                </ListItem>
                <ListItem>
                  <ListItemIcon>
                    <Box
                      sx={{
                        bgcolor: "warning.main",
                        color: "white",
                        borderRadius: "50%",
                        width: 24,
                        height: 24,
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        fontSize: 14,
                        fontWeight: "bold",
                      }}
                    >
                      4
                    </Box>
                  </ListItemIcon>
                  <ListItemText
                    primary="Analyze Results"
                    secondary="View interactive charts, model performance, and export reports"
                  />
                </ListItem>
              </List>
            </CardContent>
          </Card>
        </Box>
      </Box>
    </Box>
  );
};

export default Dashboard;
