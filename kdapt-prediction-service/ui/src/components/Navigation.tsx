import React from "react";
import { useNavigate, useLocation } from "react-router-dom";
import {
  AppBar,
  Toolbar,
  Typography,
  Tabs,
  Tab,
  Box,
  Chip,
} from "@mui/material";
import {
  Dashboard as DashboardIcon,
  QuestionAnswer,
  CloudUpload,
  Assessment,
  TrendingUp,
} from "@mui/icons-material";

const Navigation: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();

  const getTabValue = () => {
    const path = location.pathname;
    if (path === "/") return 0;
    if (path.startsWith("/questions")) return 1;
    if (path.startsWith("/sessions")) return 2;
    if (path.startsWith("/upload")) return 3;
    return 0;
  };

  const handleTabChange = (event: React.SyntheticEvent, newValue: number) => {
    const routes = ["/", "/questions", "/sessions", "/upload"];
    navigate(routes[newValue]);
  };

  return (
    <AppBar
      position="static"
      elevation={1}
      sx={{ background: "linear-gradient(135deg, #667eea 0%, #764ba2 100%)" }}
    >
      <Toolbar>
        <Typography
          variant="h6"
          component="div"
          sx={{ flexGrow: 1, fontWeight: 600 }}
        >
          🤖 KDAPT Prediction Analytics
          <Chip
            label="Beta"
            size="small"
            sx={{
              ml: 2,
              backgroundColor: "rgba(255,255,255,0.2)",
              color: "white",
              fontSize: "0.75rem",
            }}
          />
        </Typography>

        <Box sx={{ display: "flex", alignItems: "center" }}>
          <Tabs
            value={getTabValue()}
            onChange={handleTabChange}
            textColor="inherit"
            indicatorColor="secondary"
            sx={{
              "& .MuiTabs-indicator": {
                backgroundColor: "white",
                height: 3,
                borderRadius: 1.5,
              },
              "& .MuiTab-root": {
                color: "rgba(255,255,255,0.8)",
                fontWeight: 500,
                minHeight: 48,
                "&.Mui-selected": {
                  color: "white",
                },
                "&:hover": {
                  color: "white",
                  backgroundColor: "rgba(255,255,255,0.1)",
                },
              },
            }}
          >
            <Tab
              icon={<DashboardIcon sx={{ fontSize: 20 }} />}
              label="Dashboard"
              iconPosition="start"
              sx={{ minWidth: 120 }}
            />
            <Tab
              icon={<QuestionAnswer sx={{ fontSize: 20 }} />}
              label="Questions"
              iconPosition="start"
              sx={{ minWidth: 120 }}
            />
            <Tab
              icon={<Assessment sx={{ fontSize: 20 }} />}
              label="Sessions"
              iconPosition="start"
              sx={{ minWidth: 120 }}
            />
            <Tab
              icon={<CloudUpload sx={{ fontSize: 20 }} />}
              label="Upload"
              iconPosition="start"
              sx={{ minWidth: 120 }}
            />
          </Tabs>
        </Box>
      </Toolbar>
    </AppBar>
  );
};

export default Navigation;
