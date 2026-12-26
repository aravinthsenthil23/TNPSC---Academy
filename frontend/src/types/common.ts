export interface TrendPoint {
  label: string;
  registrations: number;
}

export interface DistributionPoint {
  name: string;
  value: number;
}

export interface ApiSuccessResponse<T> {
  success: true;
  data: T;
  message?: string | null;
}

export interface ApiErrorDetail {
  field?: string;
  message: string;
  type?: string;
}

export interface ApiErrorResponse {
  success: false;
  error: {
    code: string;
    message: string;
    status_code: number;
    details?: ApiErrorDetail[] | unknown;
    request_id?: string | null;
  };
}

export interface PaginatedData<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface DependencyHealth {
  status: string;
  detail: string;
}

export interface ReadinessReport {
  status: string;
  service: string;
  version: string;
  dependencies: Record<string, DependencyHealth>;
  timestamp: string;
}
