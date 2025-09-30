import apiClient, { apiRequest, ListParams } from './client';

// Types
export interface PerformanceMetric {
  id: string;
  metric_name: string;
  metric_value: number;
  metric_unit?: string;
  agent_id?: string;
  crew_id?: string;
  workflow_id?: string;
  labels: Record<string, string>;
  recorded_at: string;
}

export interface PerformanceMetricRequest {
  metric_name: string;
  metric_value: number;
  metric_unit?: string;
  agent_id?: string;
  crew_id?: string;
  workflow_id?: string;
  labels: Record<string, string>;
}

export interface SystemHealth {
  status: 'healthy' | 'degraded' | 'unhealthy';
  timestamp: string;
  uptime_seconds: number;
  version: string;
  database: {
    status: 'healthy' | 'unhealthy';
    response_time?: string;
    error?: string;
  };
  redis: {
    status: 'healthy' | 'unhealthy';
    response_time?: string;
    error?: string;
  };
  cerebras_api: {
    status: 'healthy' | 'unhealthy';
    response_time?: string;
    error?: string;
  };
  cpu_usage: number;
  memory_usage: number;
  disk_usage: number;
}

export interface DashboardMetrics {
  total_agents: number;
  total_crews: number;
  total_workflows: number;
  total_executions: number;
  executions_today: number;
  executions_this_week: number;
  executions_this_month: number;
  success_rate_24h: number;
  success_rate_7d: number;
  success_rate_30d: number;
  average_execution_time: number;
  total_tokens_used: number;
  average_tokens_per_execution: number;
  recent_executions: Array<{
    timestamp: string;
    type: string;
    message: string;
    metadata: Record<string, any>;
  }>;
  recent_errors: Array<{
    timestamp: string;
    type: string;
    message: string;
    metadata: Record<string, any>;
  }>;
  system_health: SystemHealth;
}

export interface LogQueryRequest {
  workflow_execution_id?: string;
  agent_id?: string;
  crew_id?: string;
  log_type?: string;
  search_term?: string;
  start_time?: string;
  end_time?: string;
  page: number;
  page_size: number;
}

export interface LogQueryResponse {
  logs: Array<{
    id: string;
    timestamp: string;
    type: string;
    message: string;
    details?: Record<string, any>;
    agent_name?: string;
    crew_name?: string;
    task_name?: string;
  }>;
  total_count: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface SuccessRateAnalytics {
  time_range: string;
  total_executions: number;
  successful_executions: number;
  success_rate: number;
  status_breakdown: Array<{
    status: string;
    count: number;
  }>;
}

export interface PerformanceAnalytics {
  metric_name: string;
  time_range: string;
  data_points: number;
  average: number;
  min: number;
  max: number;
  std_dev: number;
}

export interface RealTimeMetrics {
  timestamp: string;
  system_status: 'healthy' | 'degraded' | 'unhealthy';
  cpu_usage: number;
  memory_usage: number;
  active_connections: number;
  queue_size: number;
  error_rate: number;
}

export interface RealTimeExecutions {
  active_executions: Array<{
    execution_id: string;
    workflow_id: string;
    workflow_name: string;
    status: string;
    progress?: number;
    started_at: string;
  }>;
  recent_completions: Array<{
    execution_id: string;
    workflow_id: string;
    workflow_name: string;
    status: string;
    duration: number;
    completed_at: string;
  }>;
  system_load: number;
}

// API functions
export const monitoringApi = {
  // Get dashboard metrics
  getDashboardMetrics: async (): Promise<DashboardMetrics> => {
    return apiRequest.get('/monitoring/dashboard');
  },

  // Get system health
  getSystemHealth: async (): Promise<SystemHealth> => {
    return apiRequest.get('/monitoring/health');
  },

  // Record performance metric
  recordMetric: async (metric: PerformanceMetricRequest): Promise<PerformanceMetric> => {
    return apiRequest.post('/monitoring/metrics', metric);
  },

  // Get performance metrics
  getMetrics: async (params?: ListParams & {
    metric_name?: string;
    agent_id?: string;
    crew_id?: string;
    workflow_id?: string;
    start_time?: string;
    end_time?: string;
  }): Promise<PerformanceMetric[]> => {
    const queryString = new URLSearchParams();
    
    if (params?.metric_name) queryString.append('metric_name', params.metric_name);
    if (params?.agent_id) queryString.append('agent_id', params.agent_id);
    if (params?.crew_id) queryString.append('crew_id', params.crew_id);
    if (params?.workflow_id) queryString.append('workflow_id', params.workflow_id);
    if (params?.start_time) queryString.append('start_time', params.start_time);
    if (params?.end_time) queryString.append('end_time', params.end_time);
    if (params?.page) queryString.append('skip', String((params.page - 1) * (params.page_size || 100)));
    if (params?.page_size) queryString.append('limit', String(params.page_size));

    return apiRequest.get(`/monitoring/metrics${queryString.toString() ? `?${queryString.toString()}` : ''}`);
  },

  // Get metric names
  getMetricNames: async (): Promise<{ metric_names: string[] }> => {
    return apiRequest.get('/monitoring/metrics/names');
  },

  // Query logs
  queryLogs: async (request: LogQueryRequest): Promise<LogQueryResponse> => {
    return apiRequest.post('/monitoring/logs', request);
  },

  // Get success rate analytics
  getSuccessRateAnalytics: async (time_range: string = '24h'): Promise<SuccessRateAnalytics> => {
    return apiRequest.get(`/monitoring/analytics/success-rate?time_range=${time_range}`);
  },

  // Get performance analytics
  getPerformanceAnalytics: async (metric_name: string, time_range: string = '24h'): Promise<PerformanceAnalytics> => {
    return apiRequest.get(`/monitoring/analytics/performance?metric_name=${metric_name}&time_range=${time_range}`);
  },

  // Get real-time execution data
  getRealTimeExecutions: async (limit: number = 20): Promise<RealTimeExecutions> => {
    return apiRequest.get(`/monitoring/real-time/executions?limit=${limit}`);
  },

  // Get real-time metrics
  getRealTimeMetrics: async (): Promise<RealTimeMetrics> => {
    return apiRequest.get('/monitoring/real-time/metrics');
  },
};

// Alert types and severity levels
export const ALERT_TYPES = {
  SYSTEM: 'system',
  PERFORMANCE: 'performance',
  ERROR: 'error',
  WARNING: 'warning',
  INFO: 'info',
} as const;

export const ALERT_SEVERITY = {
  CRITICAL: 'critical',
  HIGH: 'high',
  MEDIUM: 'medium',
  LOW: 'low',
  INFO: 'info',
} as const;

// Metric names
export const METRIC_NAMES = {
  // Execution metrics
  WORKFLOW_DURATION: 'workflow_duration_seconds',
  WORKFLOW_EXECUTIONS: 'workflow_executions_total',
  AGENT_EXECUTIONS: 'agent_executions_total',
  CREW_EXECUTIONS: 'crew_executions_total',
  
  // Performance metrics
  CPU_USAGE: 'cpu_usage_percent',
  MEMORY_USAGE: 'memory_usage_percent',
  DISK_USAGE: 'disk_usage_percent',
  
  // API metrics
  API_REQUESTS: 'api_requests_total',
  API_REQUEST_DURATION: 'api_request_duration_seconds',
  API_ERRORS: 'api_errors_total',
  
  // System metrics
  DATABASE_CONNECTIONS: 'database_connections',
  REDIS_CONNECTIONS: 'redis_connections',
  WEBSOCKET_CONNECTIONS: 'websocket_connections',
  
  // AI metrics
  TOKEN_USAGE: 'token_usage_total',
  API_CALLS: 'api_calls_total',
  LATENCY: 'latency_seconds',
} as const;

// Time ranges
export const TIME_RANGES = {
  '1h': 'Last Hour',
  '24h': 'Last 24 Hours',
  '7d': 'Last 7 Days',
  '30d': 'Last 30 Days',
  '90d': 'Last 90 Days',
} as const;

export type TimeRange = keyof typeof TIME_RANGES;

// Helper functions
export const monitoringUtils = {
  // Get status color
  getStatusColor: (status: 'healthy' | 'degraded' | 'unhealthy'): string => {
    const colors = {
      healthy: 'text-green-600 bg-green-100',
      degraded: 'text-yellow-600 bg-yellow-100',
      unhealthy: 'text-red-600 bg-red-100',
    };
    return colors[status];
  },

  // Get metric color based on value and thresholds
  getMetricColor: (value: number, thresholds: { warning: number; critical: number }): string => {
    if (value >= thresholds.critical) return 'text-red-600';
    if (value >= thresholds.warning) return 'text-yellow-600';
    return 'text-green-600';
  },

  // Format uptime
  formatUptime: (seconds: number): string => {
    const days = Math.floor(seconds / 86400);
    const hours = Math.floor((seconds % 86400) / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    
    if (days > 0) {
      return `${days}d ${hours}h ${minutes}m`;
    } else if (hours > 0) {
      return `${hours}h ${minutes}m`;
    } else {
      return `${minutes}m`;
    }
  },

  // Format percentage
  formatPercentage: (value: number, decimals: number = 1): string => {
    return `${value.toFixed(decimals)}%`;
  },

  // Get time range in milliseconds
  getTimeRangeMs: (range: TimeRange): number => {
    const ranges = {
      '1h': 3600000,
      '24h': 86400000,
      '7d': 604800000,
      '30d': 2592000000,
      '90d': 7776000000,
    };
    return ranges[range];
  },

  // Calculate trend
  calculateTrend: (current: number, previous: number): { direction: 'up' | 'down' | 'stable'; percentage: number } => {
    if (previous === 0) {
      return { direction: current > 0 ? 'up' : 'stable', percentage: current > 0 ? 100 : 0 };
    }
    
    const percentage = ((current - previous) / previous) * 100;
    
    if (percentage > 5) {
      return { direction: 'up', percentage };
    } else if (percentage < -5) {
      return { direction: 'down', percentage };
    } else {
      return { direction: 'stable', percentage };
    }
  },

  // Get health status icon
  getHealthIcon: (status: 'healthy' | 'degraded' | 'unhealthy'): string => {
    const icons = {
      healthy: '✅',
      degraded: '⚠️',
      unhealthy: '❌',
    };
    return icons[status];
  },

  // Get execution type color
  getExecutionTypeColor: (type: ExecutionType): string => {
    const colors = {
      info: 'text-blue-600 bg-blue-100',
      warning: 'text-yellow-600 bg-yellow-100',
      error: 'text-red-600 bg-red-100',
      debug: 'text-gray-600 bg-gray-100',
      metric: 'text-green-600 bg-green-100',
    };
    return colors[type] || 'text-gray-600 bg-gray-100';
  },

  // Get execution type icon
  getExecutionTypeIcon: (type: ExecutionType): string => {
    const icons = {
      info: 'ℹ️',
      warning: '⚠️',
      error: '❌',
      debug: '🐛',
      metric: '📊',
    };
    return icons[type] || '📝';
  },
};

export default monitoringApi;