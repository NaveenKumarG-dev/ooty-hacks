/**
 * Reference API client for FIRELINE Frontend (Vite + React + TypeScript).
 * Copy into `src/lib/apiClient.ts` without installing any Python/ML packages.
 */

import type {
  CapabilitiesResponse,
  ContainOptimizationResponse,
  EnvironmentResponse,
  HealthResponse,
  InterventionApplyRequest,
  InterventionApplyResponse,
  PreventAnalysisResponse,
  ReactForecastRequest,
  ReactForecastResponse,
  ScenarioListResponse,
  SimulationCreateRequest,
  SimulationSession,
  SimulationStepHistoryResponse,
} from "../../schemas/typescript";

const BASE_URL =
  (typeof import.meta !== "undefined" && (import.meta as any).env?.VITE_API_BASE_URL) ||
  "http://localhost:8000/api/v1";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => null);
    const msg = errBody?.error?.message ?? `HTTP ${res.status} on ${path}`;
    throw new Error(msg);
  }
  return (await res.json()) as T;
}

export const firelineApi = {
  health: () => request<HealthResponse>("/health"),
  capabilities: () => request<CapabilitiesResponse>("/capabilities"),
  listScenarios: (category?: string) =>
    request<ScenarioListResponse>(
      `/scenarios${category ? `?category=${encodeURIComponent(category)}` : ""}`
    ),
  getEnvironment: (scenarioId: string) =>
    request<EnvironmentResponse>(`/scenarios/${scenarioId}/environment`),
  getPrevent: (scenarioId: string, includeFactors = true) =>
    request<PreventAnalysisResponse>(
      `/prevent/scenarios/${scenarioId}?include_factors=${includeFactors}`
    ),
  runReactForecast: (body: ReactForecastRequest) =>
    request<ReactForecastResponse>("/react/forecast", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getModelGeneratedReact: (scenarioId: "ar35846_2019" | "co38720_2023") =>
    request<ReactForecastResponse>(
      `/react/forecasts/${scenarioId}?source=model_generated`
    ),
  createSimulation: (body: SimulationCreateRequest) =>
    request<SimulationSession>("/simulations", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getSimulationHistory: (sessionId: string) =>
    request<SimulationStepHistoryResponse>(`/simulations/${sessionId}/history`),
  applyIntervention: (sessionId: string, body: InterventionApplyRequest) =>
    request<InterventionApplyResponse>(`/simulations/${sessionId}/interventions`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getContainPlan: (scenarioId: string) =>
    request<ContainOptimizationResponse>(`/contain/plans/${scenarioId}`),
};
