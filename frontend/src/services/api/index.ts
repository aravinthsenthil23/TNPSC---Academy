import { adaptiveApi } from "@/services/api/adaptive.api";
import { adminApi } from "@/services/api/admin.api";
import { analyticsApi } from "@/services/api/analytics.api";
import { authApi } from "@/services/api/auth.api";
import { copilotApi } from "@/services/api/copilot.api";
import { currentAffairsApi } from "@/services/api/currentAffairs.api";
import { examsApi } from "@/services/api/exams.api";
import { API_BASE_URL, ApiClientError } from "@/services/api/http";
import { knowledgeApi } from "@/services/api/knowledge.api";
import { learningApi } from "@/services/api/learning.api";
import { researchApi } from "@/services/api/research.api";
import { practiceApi } from "@/services/api/practice.api";
import { syllabusApi } from "@/services/api/syllabus.api";
import { tnpscApi } from "@/services/api/tnpsc.api";

export {
  API_BASE_URL,
  ApiClientError,
  adaptiveApi,
  adminApi,
  analyticsApi,
  authApi,
  copilotApi,
  currentAffairsApi,
  examsApi,
  knowledgeApi,
  learningApi,
  practiceApi,
  researchApi,
  syllabusApi,
  tnpscApi,
};

export const apiClient = {
  ...authApi,
  ...adminApi,
  ...syllabusApi,
  ...knowledgeApi,
  ...learningApi,
  ...practiceApi,
  ...researchApi,
  ...examsApi,
  ...copilotApi,
  ...analyticsApi,
  ...adaptiveApi,
  ...currentAffairsApi,
  ...tnpscApi,
};
