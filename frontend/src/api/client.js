import axios from "axios";

const baseURL = import.meta.env.VITE_API_URL || "http://localhost:8000";

const apiClient = axios.create({
  baseURL,
  timeout: 30000,
});

export const checkHealth = () => apiClient.get("/health");

export const uploadFile = (file, sessionId) => {
  const formData = new FormData();
  formData.append("file", file);
  if (sessionId) formData.append("session_id", sessionId);
  return apiClient.post("/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
};

export const connectDatabase = (connectionDetails, sessionId) =>
  apiClient.post("/connect", { ...connectionDetails, session_id: sessionId });

export default apiClient;
