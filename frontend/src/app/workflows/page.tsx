'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { DashboardLayout } from '@/components/layout/DashboardLayout';
import { WorkflowList } from '@/components/workflows/WorkflowList';
import { WorkflowCreateModal } from '@/components/workflows/WorkflowCreateModal';
import { Button } from '@/components/ui/Button';
import { PlusIcon } from 'lucide-react';
import { workflowsApi } from '@/lib/api/workflows';
import { LoadingSpinner } from '@/components/ui/LoadingSpinner';
import { ErrorMessage } from '@/components/ui/ErrorMessage';

export default function WorkflowsPage() {
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('all');

  const { data: workflows, isLoading, error, refetch } = useQuery({
    queryKey: ['workflows', searchQuery, statusFilter],
    queryFn: () => workflowsApi.listWorkflows({
      search: searchQuery || undefined,
      status: statusFilter === 'all' ? undefined : statusFilter,
    }),
  });

  const handleWorkflowCreated = () => {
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
              Workflows
            </h1>
            <p className="text-gray-600 dark:text-gray-400">
              Design and manage your AI agent workflows
            </p>
          </div>
          
          <Button
            onClick={() => setIsCreateModalOpen(true)}
            className="btn-primary flex items-center gap-2"
          >
            <PlusIcon className="w-4 h-4" />
            Create Workflow
          </Button>
        </div>

        {/* Filters */}
        <div className="flex flex-col sm:flex-row gap-4 mb-8">
          <div className="flex-1">
            <input
              type="text"
              placeholder="Search workflows..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="input-field w-full"
            />
          </div>
          
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="select-field"
          >
            <option value="all">All Status</option>
            <option value="active">Active</option>
            <option value="inactive">Inactive</option>
            <option value="scheduled">Scheduled</option>
          </select>
        </div>

        {/* Content */}
        {isLoading ? (
          <div className="flex items-center justify-center min-h-[60vh]">
            <LoadingSpinner size="large" />
          </div>
        ) : error ? (
          <ErrorMessage 
            title="Failed to load workflows"
            message={error.message}
            onRetry={() => refetch()}
          />
        ) : (
          <WorkflowList 
            workflows={workflows || []}
            onWorkflowDeleted={() => refetch()}
            onWorkflowUpdated={() => refetch()}
          />
        )}
      </div>

      {/* Create Modal */}
      <WorkflowCreateModal
        isOpen={isCreateModalOpen}
        onClose={() => setIsCreateModalOpen(false)}
        onWorkflowCreated={handleWorkflowCreated}
      />
    </DashboardLayout>
  );
}