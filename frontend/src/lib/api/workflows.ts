import apiClient, { apiRequest, ListParams } from './client';

// Types
export interface Workflow {
  id: string;
  name: string;
  description?: string;
  crew_id: string;
  workflow_config: Record<string, any>;
  is_scheduled: boolean;
  cron_expression?: string;
  is_active: boolean;
  is_public: boolean;
  tags: string[];
  owner_id: string;
  created_at: string;
  updated_at: string;
}

export interface WorkflowSummary extends Workflow {
  execution_count?: number;
  last_execution_at?: string;
}

export interface WorkflowCreate {
  name: string;
  description?: string;
  crew_id: string;
  workflow_config?: Record<string, any>;
  is_scheduled?: boolean;
  cron_expression?: string;
  is_active?: boolean;
  is_public?: boolean;
  tags?: string[];
}

export interface WorkflowUpdate {
  name?: string;
  description?: string;
  crew_id?: string;
  workflow_config?: Record<string, any>;
  is_scheduled?: boolean;
  cron_expression?: string;
  is_active?: boolean;
  is_public?: boolean;
  tags?: string[];
}

export interface WorkflowExecutionRequest {
  input_data?: Record<string, any>;
  context?: Record<string, any>;
  triggered_by?: string;
}

export interface WorkflowExecutionResponse {
  execution_id: string;
  workflow_id: string;
  status: WorkflowStatus;
  input_data?: Record<string, any>;
  output_data?: Record<string, any>;
  error_message?: string;
  started_at?: string;
  completed_at?: string;
  duration_seconds?: number;
  created_at: string;
}

export interface WorkflowExecutionDetail extends WorkflowExecutionResponse {
  logs: ExecutionLog[];
  agent_executions: AgentExecution[];
  crew_executions: CrewExecution[];
}

export interface ExecutionLog {
  id: string;
  log_type: ExecutionType;
  message: string;
  details?: Record<string, any>;
  agent_name?: string;
  crew_name?: string;
  task_name?: string;
  timestamp: string;
}

export interface AgentExecution {
  id: string;
  agent_id: string;
  task_description: string;
  expected_output?: string;
  result?: string;
  token_usage?: Record<string, number>;
  execution_time_seconds?: number;
  started_at?: string;
  completed_at?: string;
}

export interface CrewExecution {
  id: string;
  crew_id: string;
  process_type: string;
  verbose: boolean;
  final_output?: string;
  token_usage?: Record<string, number>;
  execution_time_seconds?: number;
  started_at?: string;
  completed_at?: string;
}

export interface WorkflowMetrics {
  workflow_id: string;
  total_executions: number;
  successful_executions: number;
  failed_executions: number;
  success_rate: number;
  average_duration?: number;
  last_execution_at?: string;
}

export type WorkflowStatus = 
  | 'pending'
  | 'running' 
  | 'completed'
  | 'failed'
  | 'cancelled';

export type ExecutionType =
  | 'info'
  | 'warning'
  | 'error'
  | 'debug'
  | 'metric';

export interface WorkflowTemplate {
  id: string;
  name: string;
  description?: string;
  workflow_config: Record<string, any>;
  is_public: boolean;
  tags: string[];
}

// API functions
export const workflowsApi = {
  // List workflows with filtering and pagination
  listWorkflows: async (params?: ListParams & {
    is_active?: boolean;
    is_public?: boolean;
    search?: string;
  }): Promise<WorkflowSummary[]> => {
    const queryString = new URLSearchParams();
    
    if (params?.page) queryString.append('skip', String((params.page - 1) * (params.page_size || 100)));
    if (params?.page_size) queryString.append('limit', String(params.page_size));
    if (params?.search) queryString.append('search', params.search);
    if (params?.is_active !== undefined) queryString.append('is_active', String(params.is_active));
    if (params?.is_public !== undefined) queryString.append('is_public', String(params.is_public));

    return apiRequest.get(`/workflows${queryString.toString() ? `?${queryString.toString()}` : ''}`);
  },

  // Get specific workflow
  getWorkflow: async (id: string): Promise<Workflow> => {
    return apiRequest.get(`/workflows/${id}`);
  },

  // Create new workflow
  createWorkflow: async (workflow: WorkflowCreate): Promise<Workflow> => {
    return apiRequest.post('/workflows/', workflow);
  },

  // Update workflow
  updateWorkflow: async (id: string, updates: WorkflowUpdate): Promise<Workflow> => {
    return apiRequest.put(`/workflows/${id}`, updates);
  },

  // Delete workflow
  deleteWorkflow: async (id: string): Promise<void> => {
    return apiRequest.delete(`/workflows/${id}`);
  },

  // Execute workflow
  executeWorkflow: async (id: string, request: WorkflowExecutionRequest): Promise<{ execution_id: string; status: string; message: string }> => {
    return apiRequest.post(`/workflows/${id}/execute`, request);
  },

  // List workflow executions
  listExecutions: async (workflowId: string, params?: ListParams & {
    status?: WorkflowStatus;
  }): Promise<WorkflowExecutionResponse[]> => {
    const queryString = new URLSearchParams();
    
    if (params?.page) queryString.append('skip', String((params.page - 1) * (params.page_size || 50)));
    if (params?.page_size) queryString.append('limit', String(params.page_size));
    if (params?.status) queryString.append('status', params.status);

    return apiRequest.get(`/workflows/${workflowId}/executions${queryString.toString() ? `?${queryString.toString()}` : ''}`);
  },

  // Get execution details
  getExecution: async (workflowId: string, executionId: string): Promise<WorkflowExecutionDetail> => {
    return apiRequest.get(`/workflows/${workflowId}/executions/${executionId}`);
  },

  // Cancel workflow execution
  cancelExecution: async (workflowId: string, executionId: string): Promise<{ status: string; message: string }> => {
    return apiRequest.post(`/workflows/${workflowId}/executions/${executionId}/cancel`);
  },

  // Get workflow metrics
  getWorkflowMetrics: async (id: string): Promise<WorkflowMetrics> => {
    return apiRequest.get(`/workflows/${id}/metrics`);
  },

  // Enable workflow
  enableWorkflow: async (id: string): Promise<{ message: string; workflow: Workflow }> => {
    return apiRequest.post(`/workflows/${id}/enable`);
  },

  // Disable workflow
  disableWorkflow: async (id: string): Promise<{ message: string; workflow: Workflow }> => {
    return apiRequest.post(`/workflows/${id}/disable`);
  },

  // Duplicate workflow
  duplicateWorkflow: async (id: string, newName: string): Promise<Workflow> => {
    return apiRequest.post(`/workflows/${id}/duplicate`, { new_name: newName });
  },

  // Bulk operations
  bulkDelete: async (ids: string[]): Promise<void> => {
    return apiRequest.delete('/workflows/bulk', { data: { ids } });
  },

  bulkUpdate: async (updates: Array<{ id: string; data: Partial<WorkflowUpdate> }>): Promise<Workflow[]> => {
    return apiRequest.patch('/workflows/bulk', { updates });
  },

  bulkExecute: async (ids: string[], request: WorkflowExecutionRequest): Promise<Array<{ workflow_id: string; execution_id: string; status: string }>> => {
    return apiRequest.post('/workflows/bulk/execute', { workflow_ids: ids, request });
  },
};

// Workflow template configurations
export const WORKFLOW_TEMPLATES = {
  content_creation: {
    name: 'Content Creation Pipeline',
    description: 'Automated content creation workflow with research, writing, and review stages',
    workflow_config: {
      stages: [
        {
          name: 'Research',
          type: 'research',
          description: 'Research topic and gather information',
        },
        {
          name: 'Write',
          type: 'writing',
          description: 'Create content based on research',
        },
        {
          name: 'Review',
          type: 'review',
          description: 'Review and edit content',
        },
      ],
      settings: {
        parallel_execution: false,
        auto_publish: false,
        quality_threshold: 0.8,
      },
    },
    tags: ['content', 'automation', 'marketing'],
  },

  data_analysis: {
    name: 'Data Analysis Workflow',
    description: 'Comprehensive data analysis with collection, processing, and reporting',
    workflow_config: {
      stages: [
        {
          name: 'Collect',
          type: 'data_collection',
          description: 'Collect data from various sources',
        },
        {
          name: 'Process',
          type: 'data_processing',
          description: 'Clean and process collected data',
        },
        {
          name: 'Analyze',
          type: 'analysis',
          description: 'Perform statistical analysis',
        },
        {
          name: 'Report',
          type: 'reporting',
          description: 'Generate analysis report',
        },
      ],
      settings: {
        parallel_execution: true,
        data_validation: true,
        export_formats: ['csv', 'json', 'pdf'],
      },
    },
    tags: ['data', 'analysis', 'reporting'],
  },

  code_review: {
    name: 'Code Review Process',
    description: 'Automated code review with multiple reviewers and quality checks',
    workflow_config: {
      stages: [
        {
          name: 'Static Analysis',
          type: 'static_analysis',
          description: 'Run static analysis tools',
        },
        {
          name: 'Security Review',
          type: 'security_review',
          description: 'Check for security vulnerabilities',
        },
        {
          name: 'Performance Review',
          type: 'performance_review',
          description: 'Analyze performance implications',
        },
        {
          name: 'Final Review',
          type: 'final_review',
          description: 'Comprehensive code review',
        },
      ],
      settings: {
        parallel_execution: true,
        quality_gates: {
          coverage: 80,
          complexity: 10,
          vulnerabilities: 0,
        },
      },
    },
    tags: ['development', 'code_review', 'quality'],
  },

  customer_support: {
    name: 'Customer Support Automation',
    description: 'Automated customer support with triage, response, and escalation',
    workflow_config: {
      stages: [
        {
          name: 'Triage',
          type: 'triage',
          description: 'Categorize and prioritize support requests',
        },
        {
          name: 'Initial Response',
          type: 'initial_response',
          description: 'Provide initial automated response',
        },
        {
          name: 'Resolution',
          type: 'resolution',
          description: 'Attempt to resolve the issue',
        },
        {
          name: 'Escalation',
          type: 'escalation',
          description: 'Escalate to human agent if needed',
        },
      ],
      settings: {
        auto_response_time: 300, // 5 minutes
        escalation_threshold: 0.7,
        sentiment_analysis: true,
      },
    },
    tags: ['support', 'automation', 'customer_service'],
  },
};

// Helper functions
export const workflowUtils = {
  // Get workflow status color
  getStatusColor: (status: WorkflowStatus): string => {
    const colors = {
      pending: 'text-yellow-600 bg-yellow-100',
      running: 'text-blue-600 bg-blue-100',
      completed: 'text-green-600 bg-green-100',
      failed: 'text-red-600 bg-red-100',
      cancelled: 'text-gray-600 bg-gray-100',
    };
    return colors[status] || 'text-gray-600 bg-gray-100';
  },

  // Get workflow status icon
  getStatusIcon: (status: WorkflowStatus): string => {
    const icons = {
      pending: '⏳',
      running: '🔄',
      completed: '✅',
      failed: '❌',
      cancelled: '⏹️',
    };
    return icons[status] || '❓';
  },

  // Format duration
  formatDuration: (seconds?: number): string => {
    if (!seconds) return 'N/A';
    
    if (seconds < 60) {
      return `${seconds.toFixed(1)}s`;
    } else if (seconds < 3600) {
      const minutes = Math.floor(seconds / 60);
      const remainingSeconds = seconds % 60;
      return `${minutes}m ${remainingSeconds.toFixed(0)}s`;
    } else {
      const hours = Math.floor(seconds / 3600);
      const minutes = Math.floor((seconds % 3600) / 60);
      return `${hours}h ${minutes}m`;
    }
  },

  // Calculate success rate
  calculateSuccessRate: (metrics: WorkflowMetrics): number => {
    if (metrics.total_executions === 0) return 0;
    return (metrics.successful_executions / metrics.total_executions) * 100;
  },

  // Validate cron expression
  validateCronExpression: (expression: string): boolean => {
    // Basic cron validation (5 or 6 fields)
    const cronRegex = /^((\*|([0-9]|1[0-9]|2[0-9]|3[0-1])|(\*\/([0-9]|1[0-9]|2[0-9]|3[0-1])))(\s+)(\*|([0-9]|1[0-9]|2[0-3])|(\*\/([0-9]|1[0-9]|2[0-3])))(\s+)(\*|([1-9]|1[0-9]|2[0-9]|3[0-1])|(\*\/([1-9]|1[0-9]|2[0-9]|3[0-1])))(\s+)(\*|([1-9]|1[0-2])|(\*\/([1-9]|1[0-2])))(\s+)(\*|([0-6])|(\*\/([0-6])))(\s+(\*|([0-9]|1[0-9]|2[0-9]|3[0-1])|(\*\/([0-9]|1[0-9]|2[0-9]|3[0-1]))))?)$/;
    return cronRegex.test(expression.trim());
  },
};

export default workflowsApi;