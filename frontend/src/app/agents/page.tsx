'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { DashboardLayout } from '@/components/layout/DashboardLayout';
import { AgentList } from '@/components/agents/AgentList';
import { AgentCreateModal } from '@/components/agents/AgentCreateModal';
import { Button } from '@/components/ui/Button';
import { PlusIcon } from 'lucide-react';
import { agentsApi } from '@/lib/api/agents';
import { LoadingSpinner } from '@/components/ui/LoadingSpinner';
import { ErrorMessage } from '@/components/ui/ErrorMessage';

export default function AgentsPage() {
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedRole, setSelectedRole] = useState<string>('all');

  const { data: agents, isLoading, error, refetch } = useQuery({
    queryKey: ['agents', searchQuery, selectedRole],
    queryFn: () => agentsApi.listAgents({
      search: searchQuery || undefined,
      role: selectedRole === 'all' ? undefined : selectedRole,
    }),
  });

  const handleAgentCreated = () => {
    setIsCreateModalOpen(false);
    refetch();
  };

  return (
    <DashboardLayout>
      <div className="container mx-auto px-4 py-8">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-8">
          <div>
            <h1 className="text-3xl font-bold text-gradient-primary mb-2">
              AI Agents
            </h1>
            <p className="text-gray-600 dark:text-gray-400">
              Manage your AI agents and their configurations
            </p>
          </div>
          
          <Button
            onClick={() => setIsCreateModalOpen(true)}
            className="btn-primary flex items-center gap-2"
          >
            <PlusIcon className="w-4 h-4" />
            Create Agent
          </Button>
        </div>

        {/* Filters */}
        <div className="flex flex-col sm:flex-row gap-4 mb-8">
          <div className="flex-1">
            <input
              type="text"
              placeholder="Search agents..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="input-field w-full"
            />
          </div>
          
          <select
            value={selectedRole}
            onChange={(e) => setSelectedRole(e.target.value)}
            className="select-field"
          >
            <option value="all">All Roles</option>
            <option value="researcher">Researcher</option>
            <option value="writer">Writer</option>
            <option value="analyst">Analyst</option>
            <option value="developer">Developer</option>
            <option value="designer">Designer</option>
            <option value="manager">Manager</option>
            <option value="custom">Custom</option>
          </select>
        </div>

        {/* Content */}
        {isLoading ? (
          <div className="flex items-center justify-center min-h-[60vh]">
            <LoadingSpinner size="large" />
          </div>
        ) : error ? (
          <ErrorMessage 
            title="Failed to load agents"
            message={error.message}
            onRetry={() => refetch()}
          />
        ) : (
          <AgentList 
            agents={agents || []}
            onAgentDeleted={() => refetch()}
            onAgentUpdated={() => refetch()}
          />
        )}
      </div>

      {/* Create Modal */}
      <AgentCreateModal
        isOpen={isCreateModalOpen}
        onClose={() => setIsCreateModalOpen(false)}
        onAgentCreated={handleAgentCreated}
      />
    </DashboardLayout>
  );
}