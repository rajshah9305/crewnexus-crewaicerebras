import apiClient, { apiRequest, ListParams, PaginatedResponse } from './client';

// Types
export interface Agent {
  id: string;
  name: string;
  role: AgentRole;
  goal: string;
  backstory?: string;
  tools: string[];
  llm_config: Record<string, any>;
  max_iterations: number;
  temperature: number;
  is_template: boolean;
  is_public: boolean;
  tags: string[];
  owner_id: string;
  created_at: string;
  updated_at: string;
}

export interface AgentSummary extends Omit<Agent, 'backstory' | 'llm_config'> {
  execution_count?: number;
  last_execution_at?: string;
}

export type AgentRole = 
  | 'researcher'
  | 'writer' 
  | 'analyst'
  | 'developer'
  | 'designer'
  | 'manager'
  | 'custom';

export interface AgentCreate {
  name: string;
  role: AgentRole;
  goal: string;
  backstory?: string;
  tools?: string[];
  llm_config?: Record<string, any>;
  max_iterations?: number;
  temperature?: number;
  is_template?: boolean;
  is_public?: boolean;
  tags?: string[];
}

export interface AgentUpdate {
  name?: string;
  role?: AgentRole;
  goal?: string;
  backstory?: string;
  tools?: string[];
  llm_config?: Record<string, any>;
  max_iterations?: number;
  temperature?: number;
  is_template?: boolean;
  is_public?: boolean;
  tags?: string[];
}

export interface AgentExecutionRequest {
  task: string;
  context?: Record<string, any>;
  expected_output?: string;
}

export interface AgentExecutionResponse {
  execution_id: string;
  agent_id: string;
  task: string;
  result?: string;
  token_usage?: Record<string, number>;
  execution_time_seconds?: number;
  status: string;
  started_at: string;
  completed_at?: string;
}

export interface AgentMetrics {
  agent_id: string;
  total_executions: number;
  successful_executions: number;
  success_rate: number;
  average_execution_time: number;
  total_tokens_used: number;
  last_execution_at?: string;
}

// API functions
export const agentsApi = {
  // List agents with filtering and pagination
  listAgents: async (params?: ListParams & {
    role?: AgentRole;
    is_template?: boolean;
    is_public?: boolean;
    search?: string;
  }): Promise<AgentSummary[]> => {
    const queryString = new URLSearchParams();
    
    if (params?.page) queryString.append('skip', String((params.page - 1) * (params.page_size || 100)));
    if (params?.page_size) queryString.append('limit', String(params.page_size));
    if (params?.search) queryString.append('search', params.search);
    if (params?.role) queryString.append('role', params.role);
    if (params?.is_template !== undefined) queryString.append('is_template', String(params.is_template));
    if (params?.is_public !== undefined) queryString.append('is_public', String(params.is_public));

    return apiRequest.get(`/agents${queryString.toString() ? `?${queryString.toString()}` : ''}`);
  },

  // List agent templates
  listTemplates: async (params?: ListParams): Promise<AgentSummary[]> => {
    const queryString = new URLSearchParams();
    
    if (params?.page) queryString.append('skip', String((params.page - 1) * (params.page_size || 100)));
    if (params?.page_size) queryString.append('limit', String(params.page_size));

    return apiRequest.get(`/agents/templates${queryString.toString() ? `?${queryString.toString()}` : ''}`);
  },

  // Get specific agent
  getAgent: async (id: string): Promise<Agent> => {
    return apiRequest.get(`/agents/${id}`);
  },

  // Create new agent
  createAgent: async (agent: AgentCreate): Promise<Agent> => {
    return apiRequest.post('/agents/', agent);
  },

  // Update agent
  updateAgent: async (id: string, updates: AgentUpdate): Promise<Agent> => {
    return apiRequest.put(`/agents/${id}`, updates);
  },

  // Delete agent
  deleteAgent: async (id: string): Promise<void> => {
    return apiRequest.delete(`/agents/${id}`);
  },

  // Execute agent
  executeAgent: async (id: string, request: AgentExecutionRequest): Promise<AgentExecutionResponse> => {
    return apiRequest.post(`/agents/${id}/execute`, request);
  },

  // Get agent metrics
  getAgentMetrics: async (id: string): Promise<AgentMetrics> => {
    return apiRequest.get(`/agents/${id}/metrics`);
  },

  // Duplicate agent
  duplicateAgent: async (id: string, newName: string): Promise<Agent> => {
    return apiRequest.post(`/agents/${id}/duplicate`, { new_name: newName });
  },

  // Bulk operations
  bulkDelete: async (ids: string[]): Promise<void> => {
    return apiRequest.delete('/agents/bulk', { data: { ids } });
  },

  bulkUpdate: async (updates: Array<{ id: string; data: Partial<AgentUpdate> }>): Promise<Agent[]> => {
    return apiRequest.patch('/agents/bulk', { updates });
  },
};

// Available tools for agents
export const AVAILABLE_TOOLS = [
  'web_search',
  'file_reader',
  'file_writer',
  'code_executor',
  'calculator',
  'data_analyzer',
  'image_generator',
  'text_to_speech',
  'speech_to_text',
  'web_scraper',
  'database_query',
  'api_caller',
  'email_sender',
  'calendar_manager',
  'document_processor',
];

// Default LLM configurations
export const DEFAULT_LLM_CONFIGS = {
  cerebras_llama_8b: {
    provider: 'cerebras',
    model: 'llama3.1-8b',
    temperature: 0.7,
    max_tokens: 2048,
  },
  cerebras_llama_70b: {
    provider: 'cerebras',
    model: 'llama3.1-70b',
    temperature: 0.7,
    max_tokens: 4096,
  },
  openai_gpt4: {
    provider: 'openai',
    model: 'gpt-4',
    temperature: 0.7,
    max_tokens: 4096,
  },
  openai_gpt35: {
    provider: 'openai',
    model: 'gpt-3.5-turbo',
    temperature: 0.7,
    max_tokens: 2048,
  },
};

// Agent role configurations
export const AGENT_ROLE_CONFIGS = {
  researcher: {
    name: 'Research Expert',
    role: 'researcher' as AgentRole,
    goal: 'Conduct thorough research and gather comprehensive information on given topics',
    backstory: 'An experienced researcher with expertise in data collection, analysis, and synthesis. Skilled at finding reliable sources and presenting findings clearly.',
    tools: ['web_search', 'web_scraper', 'data_analyzer'],
    llm_config: DEFAULT_LLM_CONFIGS.cerebras_llama_8b,
  },
  writer: {
    name: 'Content Writer',
    role: 'writer' as AgentRole,
    goal: 'Create engaging, well-structured content that effectively communicates ideas',
    backstory: 'A versatile writer with experience in various formats including articles, reports, and creative content. Expert in adapting tone and style for different audiences.',
    tools: ['file_writer', 'text_to_speech'],
    llm_config: DEFAULT_LLM_CONFIGS.cerebras_llama_70b,
  },
  analyst: {
    name: 'Data Analyst',
    role: 'analyst' as AgentRole,
    goal: 'Analyze data, identify patterns, and provide actionable insights',
    backstory: 'A data scientist with strong analytical skills and expertise in statistical methods. Proficient in data visualization and interpretation.',
    tools: ['data_analyzer', 'calculator', 'database_query'],
    llm_config: DEFAULT_LLM_CONFIGS.cerebras_llama_8b,
  },
  developer: {
    name: 'Software Developer',
    role: 'developer' as AgentRole,
    goal: 'Write clean, efficient code and solve technical problems',
    backstory: 'A full-stack developer with experience in multiple programming languages and frameworks. Passionate about building robust, scalable applications.',
    tools: ['code_executor', 'file_reader', 'file_writer'],
    llm_config: DEFAULT_LLM_CONFIGS.cerebras_llama_70b,
  },
  designer: {
    name: 'Creative Designer',
    role: 'designer' as AgentRole,
    goal: 'Create visually appealing and user-friendly designs',
    backstory: 'A creative professional with expertise in visual design, user experience, and brand identity. Skilled at translating concepts into compelling visuals.',
    tools: ['image_generator', 'file_writer'],
    llm_config: DEFAULT_LLM_CONFIGS.cerebras_llama_8b,
  },
  manager: {
    name: 'Project Manager',
    role: 'manager' as AgentRole,
    goal: 'Coordinate teams, manage projects, and ensure successful delivery',
    backstory: 'An experienced project manager with strong organizational and leadership skills. Expert in planning, resource allocation, and stakeholder communication.',
    tools: ['calendar_manager', 'email_sender', 'api_caller'],
    llm_config: DEFAULT_LLM_CONFIGS.cerebras_llama_8b,
  },
};

export default agentsApi;